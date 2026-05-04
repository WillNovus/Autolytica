#!/usr/bin/env python3
# /// script
# dependencies = ["httpx>=0.27", "rich>=13"]
# ///
"""
Autolytica bulk ingestion
Reads a CSV of transactions and calls POST /api/screen for each row.

Usage:
    uv run python ingest.py transactions.csv
    uv run python ingest.py transactions.csv --output results.csv
    uv run python ingest.py transactions.csv --concurrency 5
    uv run python ingest.py --sample                        # print sample CSV to stdout
    uv run python ingest.py --sample sample_transactions.csv  # write sample to file

CSV columns (all optional except starred):
    amount*              Numeric USD value
    asset_type           FIAT | CRYPTO | SECURITIES | REAL_ESTATE  (default: FIAT)
    origin_country*      ISO-2 country code (e.g. US, RU, KY)
    destination_country* ISO-2 country code
    customer_name*       Entity/customer identifier
    account_age_days*    Integer days since account opened
    parties              Comma-separated entity names
    documents            Comma-separated filenames
    mixer_used           true | false  (CRYPTO only, default: false)
    wallet_age_days      Integer days  (CRYPTO only, default: 365)
"""

import argparse
import asyncio
import csv
import sys
from pathlib import Path

import httpx
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table

console = Console()

# ── Sample CSV ─────────────────────────────────────────────────────────────────

SAMPLE_CSV = """\
amount,asset_type,origin_country,destination_country,parties,documents,mixer_used,wallet_age_days,customer_name,account_age_days
95000,CRYPTO,RU,KY,"narcotics_cartel_xyz,shell_co_ltd",invoice_001.pdf,true,3,offshore_minister_holdings,14
250000,FIAT,IR,CH,"alpha_trading,beta_consulting",contract.pdf,false,365,tehran_exports_llc,90
5000,FIAT,US,GB,acme_corp,,false,365,john_smith_enterprises,730
85000,FIAT,CN,VG,"dragon_holdings,pacific_ventures",bill_of_lading.pdf,false,365,guangzhou_trade_co,180
48000,CRYPTO,KP,BM,crypto_wallet_x,,true,2,anonymous_entity_kp,5
12000,FIAT,DE,FR,munich_gmbh,invoice.pdf,false,365,legitimate_business_de,1095
75000,REAL_ESTATE,RU,PA,"property_co,shell_trust",,false,365,moscow_realty_group,45
9800,FIAT,US,US,domestic_corp,,false,365,structuring_customer,2190
9700,FIAT,US,US,domestic_corp,,false,365,structuring_customer,2190
9500,FIAT,US,US,domestic_corp,,false,365,structuring_customer,2190
32000,SECURITIES,GB,IE,uk_fund_mgmt,prospectus.pdf,false,365,london_asset_co,540
15000,CRYPTO,SY,AE,,,,1,syria_wallet_001,3
110000,FIAT,BR,CH,"import_co,export_co",manifest.pdf,false,365,sao_paulo_trading,365
7500,FIAT,CA,US,canadian_client,,false,365,toronto_corp,900
500000,FIAT,MM,SG,"military_co,proxy_ltd",shell_invoice.pdf,false,365,myanmar_conglomerate,60
"""

# ── CSV parsing ────────────────────────────────────────────────────────────────

def _get(row: dict, key: str, default: str = "") -> str:
    for k, v in row.items():
        if k.strip().lower() == key.lower():
            return (v or "").strip()
    return default


def parse_row(row: dict) -> dict:
    asset_type = _get(row, "asset_type", "FIAT").upper() or "FIAT"

    parties_raw = _get(row, "parties")
    parties = [p.strip() for p in parties_raw.split(",") if p.strip()]

    documents_raw = _get(row, "documents")
    documents = [d.strip() for d in documents_raw.split(",") if d.strip()]

    mixer_raw = _get(row, "mixer_used", "false")
    mixer_used = mixer_raw.lower() in ("true", "1", "yes")

    return {
        "amount": float(_get(row, "amount", "0") or 0),
        "asset_type": asset_type,
        "origin_country": _get(row, "origin_country", "US") or "US",
        "destination_country": _get(row, "destination_country", "US") or "US",
        "parties": parties,
        "documents": documents,
        "mixer_used": mixer_used,
        "wallet_age_days": int(_get(row, "wallet_age_days", "365") or 365),
        "customer_name": _get(row, "customer_name", "unknown") or "unknown",
        "account_age_days": int(_get(row, "account_age_days", "365") or 365),
    }


# ── API call ───────────────────────────────────────────────────────────────────

async def screen_row(
    client: httpx.AsyncClient,
    base_url: str,
    row_num: int,
    payload: dict,
    delay: float,
) -> dict:
    if delay > 0:
        await asyncio.sleep(delay)
    base = {
        "row": row_num,
        "customer_name": payload.get("customer_name"),
        "amount": payload.get("amount"),
        "asset_type": payload.get("asset_type"),
        "origin_country": payload.get("origin_country"),
        "destination_country": payload.get("destination_country"),
    }
    try:
        resp = await client.post(
            f"{base_url}/api/screen",
            json=payload,
            timeout=120.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            **base,
            "status": "ok",
            "risk_score": data.get("risk_score"),
            "reporting_status": data.get("reporting_status"),
            "case_id": data.get("case_id"),
            "db_record_id": data.get("db_record_id"),
            "alerts": " | ".join(data.get("alerts") or []),
            "risk_factors": " | ".join(data.get("risk_factors") or []),
            "error": "",
        }
    except Exception as exc:
        return {
            **base,
            "status": "error",
            "risk_score": None,
            "reporting_status": None,
            "case_id": None,
            "db_record_id": None,
            "alerts": "",
            "risk_factors": "",
            "error": str(exc),
        }


# ── Main runner ────────────────────────────────────────────────────────────────

async def run(args: argparse.Namespace) -> None:
    csv_path = Path(args.input)
    if not csv_path.exists():
        console.print(f"[red]File not found: {csv_path}[/red]")
        sys.exit(1)

    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)

    if not raw_rows:
        console.print("[yellow]CSV is empty — nothing to do.[/yellow]")
        sys.exit(0)

    # Validate + parse all rows before sending anything
    payloads: list[tuple[int, dict]] = []
    parse_errors = []
    for i, row in enumerate(raw_rows, 1):
        try:
            payloads.append((i, parse_row(row)))
        except Exception as exc:
            parse_errors.append((i, str(exc)))

    if parse_errors:
        console.print("[red bold]CSV parse errors — fix before ingesting:[/red bold]")
        for row_num, msg in parse_errors:
            console.print(f"  Row {row_num}: {msg}")
        sys.exit(1)

    console.rule("[bold indigo]Autolytica Bulk Ingestion[/bold indigo]")
    console.print(f"  Input        {csv_path.resolve()}")
    console.print(f"  Rows         {len(payloads)}")
    console.print(f"  API          {args.api}")
    console.print(f"  Concurrency  {args.concurrency}")
    if args.delay > 0:
        console.print(f"  Delay        {args.delay}s between requests")
    if args.output:
        console.print(f"  Output       {args.output}")
    if args.dry_run:
        console.print("\n[yellow]Dry run — no requests will be sent.[/yellow]")
        console.print("\n[bold]Parsed payloads:[/bold]")
        for row_num, payload in payloads:
            console.print(f"  Row {row_num:>3}: {payload}")
        return
    console.print()

    # Send requests with bounded concurrency
    results: list[dict] = []
    semaphore = asyncio.Semaphore(args.concurrency)

    async def bounded(client: httpx.AsyncClient, row_num: int, payload: dict) -> dict:
        async with semaphore:
            return await screen_row(client, args.api, row_num, payload, args.delay)

    async with httpx.AsyncClient() as client:
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task_id = progress.add_task("Screening transactions", total=len(payloads))
            tasks = [bounded(client, rn, pl) for rn, pl in payloads]
            for coro in asyncio.as_completed(tasks):
                result = await coro
                results.append(result)
                progress.advance(task_id)

    results.sort(key=lambda r: r["row"])

    # ── Summary ────────────────────────────────────────────────────────────────
    ok = [r for r in results if r["status"] == "ok"]
    errors = [r for r in results if r["status"] == "error"]
    sar = [r for r in ok if r.get("reporting_status") == "SAR_FILED"]
    pending = [r for r in ok if r.get("reporting_status") == "PENDING_REVIEW"]
    scores = [r["risk_score"] for r in ok if r["risk_score"] is not None]

    table = Table(title="Ingestion Summary", show_header=True, header_style="bold")
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")
    table.add_row("Total rows", str(len(results)))
    table.add_row("Successful", str(len(ok)))
    table.add_row("Errors", str(len(errors)), style="red" if errors else "green")
    table.add_row("SAR Filed", str(len(sar)), style="red" if sar else "")
    table.add_row("Pending Review", str(len(pending)))
    if scores:
        table.add_row("Avg Risk Score", f"{sum(scores) / len(scores):.1f}")
        table.add_row("Max Risk Score", str(max(scores)))
    console.print(table)

    if errors:
        console.print("\n[red bold]Failed rows:[/red bold]")
        for r in errors:
            console.print(f"  Row {r['row']:>3} ({r.get('customer_name')}): {r['error']}")

    # ── Write output CSV ───────────────────────────────────────────────────────
    if args.output:
        out_path = Path(args.output)
        with out_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
            writer.writeheader()
            writer.writerows(results)
        console.print(f"\n[green]Results written → {out_path.resolve()}[/green]")

    if errors:
        sys.exit(1)


# ── CLI ────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ingest",
        description="Autolytica bulk ingestion — screens a CSV of transactions via the API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  uv run python ingest.py transactions.csv
  uv run python ingest.py transactions.csv -o results.csv
  uv run python ingest.py transactions.csv --concurrency 5
  uv run python ingest.py transactions.csv --dry-run
  uv run python ingest.py --sample                         # print template to stdout
  uv run python ingest.py --sample sample_transactions.csv # write template to file
        """,
    )
    parser.add_argument(
        "input",
        nargs="?",
        help="Path to input CSV file",
    )
    parser.add_argument(
        "--output", "-o",
        metavar="FILE",
        help="Write results to this CSV file",
    )
    parser.add_argument(
        "--api",
        default="http://localhost:8000",
        metavar="URL",
        help="API base URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--concurrency", "-c",
        type=int,
        default=3,
        metavar="N",
        help="Max concurrent requests (default: 3). Increase carefully — SQLite has no row-level locking.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="Seconds to wait between each request (default: 0). Use if the LLM API rate-limits you.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and validate the CSV without sending any requests",
    )
    parser.add_argument(
        "--sample",
        nargs="?",
        const="-",
        metavar="FILE",
        help="Write a 15-row sample CSV template. Omit FILE to print to stdout.",
    )

    args = parser.parse_args()

    if args.sample is not None:
        if args.sample == "-":
            sys.stdout.write(SAMPLE_CSV)
        else:
            Path(args.sample).write_text(SAMPLE_CSV, encoding="utf-8")
            console.print(f"[green]Sample written → {args.sample}[/green]")
        return

    if not args.input:
        parser.error("input CSV is required (or use --sample to generate a template)")

    asyncio.run(run(args))


if __name__ == "__main__":
    main()

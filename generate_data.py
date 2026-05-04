#!/usr/bin/env python3
# /// script
# dependencies = ["faker>=24.0", "rich>=13"]
# ///
"""
Autolytica synthetic transaction generator
Produces a CSV that exercises every AML pipeline path and risk scoring dimension.

Scoring reference (from autolytica/aml/nodes.py):
    sanctions hit      +40 per entity
    pep_status         +35
    CRYPTO risk factor +25 each  (CRYPTO_MIXER, NEW_WALLET, DARKNET_CONNECTION)
    HIGH_RISK factor   +20 each  (HIGH_RISK_{country})
    document risk code +15 each  (INVOICE_MISMATCH, PHANTOM_SHIPMENT, …)
    alert              +10 each  (STRUCTURING_PATTERN, UNIFORM_TRANSACTIONS, …)

Routing triggers:
    asset_type == CRYPTO          → crypto_analysis node
    amount > 100,000              → geographic_risk_assessment node
    account_age_days < 7          → enhanced_due_diligence node
    all others                    → document_analysis → behavioral_analysis

PEP detection:  customer name contains "gov", "minister", or "official"
Sanctions:      party name contains "narcotics_cartel_xyz", "terror_group_abc",
                or "sanctioned_russian_bank"

Note on structuring: behavioral_analysis compares the current transaction against
transaction_history passed in the request. The ingest script sends history=[], so
structuring rows are stored in the DB and visible via SQL queries but the per-row
STRUCTURING_PATTERN alert will not fire unless history is pre-populated.
"""

import argparse
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

from faker import Faker
from rich.console import Console
from rich.table import Table

console = Console()

# ── AML constants (mirrored exactly from autolytica/aml/nodes.py) ──────────────

HIGH_RISK_COUNTRIES = ["IR", "KP", "SY", "CU", "MM", "RU"]
TAX_HAVENS          = ["KY", "VG", "BM", "PA", "MT", "AE"]
SANCTIONED_ENTITIES = [
    "narcotics_cartel_xyz",
    "terror_group_abc",
    "sanctioned_russian_bank",
]
DARKNET_MARKETS = ["AlphaMarket", "Dark0d3", "Hydra"]

# Countries that won't trigger geographic risk flags
SAFE_COUNTRIES = ["US", "GB", "DE", "FR", "JP", "AU", "CA", "CH", "SG",
                  "HK", "NL", "IE", "SE", "NO", "DK", "IN", "BR", "ZA"]

ASSET_TYPES    = ["FIAT", "CRYPTO", "SECURITIES", "REAL_ESTATE"]
ASSET_WEIGHTS  = [65, 15, 15, 5]

# Document names that the LLM document_analysis node is prompted to flag
SUSPICIOUS_DOCS = [
    "phantom_invoice.pdf",
    "backdated_contract.pdf",
    "mismatched_invoice.pdf",
    "prohibited_goods_manifest.pdf",
    "shell_company_cert.pdf",
    "trade_based_laundering_docs.pdf",
]
CLEAN_DOCS = {
    "FIAT":        ["invoice.pdf", "bill_of_lading.pdf", "letter_of_credit.pdf",
                    "contract.pdf", "purchase_order.pdf", "shipping_manifest.pdf",
                    "customs_declaration.pdf"],
    "CRYPTO":      ["wallet_verification.pdf", "exchange_confirmation.pdf"],
    "SECURITIES":  ["prospectus.pdf", "share_certificate.pdf",
                    "trade_confirmation.pdf", "fund_statement.pdf"],
    "REAL_ESTATE": ["deed.pdf", "property_assessment.pdf",
                    "purchase_agreement.pdf", "title_certificate.pdf"],
}

# PEP detection keywords (from _check_pep in nodes.py)
PEP_KEYWORDS = ["minister", "gov", "official"]


# ── Utilities ──────────────────────────────────────────────────────────────────

def _slug(s: str) -> str:
    """Convert a Faker-generated string to a snake_case identifier."""
    for ch in (" ", ",", ".", "'", "-", "&", "/"):
        s = s.replace(ch, "_")
    return s.lower().strip("_")


def _row(
    amount: float,
    asset_type: str,
    origin: str,
    destination: str,
    parties: list[str],
    documents: list[str],
    mixer_used: bool,
    wallet_age_days: int,
    customer_name: str,
    account_age_days: int,
) -> dict:
    return {
        "amount":               round(amount, 2),
        "asset_type":           asset_type,
        "origin_country":       origin,
        "destination_country":  destination,
        "parties":              ",".join(parties),
        "documents":            ",".join(documents),
        "mixer_used":           str(mixer_used).lower(),
        "wallet_age_days":      wallet_age_days,
        "customer_name":        customer_name,
        "account_age_days":     account_age_days,
    }


# ── Scenario generators ────────────────────────────────────────────────────────

def _clean(fake: Faker) -> list[dict]:
    """Standard legitimate business transaction. No risk flags expected."""
    asset = random.choices(ASSET_TYPES, weights=ASSET_WEIGHTS)[0]
    origin = random.choice(SAFE_COUNTRIES)
    dest   = random.choice([c for c in SAFE_COUNTRIES if c != origin])
    docs   = random.sample(CLEAN_DOCS[asset], k=random.randint(0, 2))
    return [_row(
        amount          = random.uniform(500, 48_000),
        asset_type      = asset,
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company()) for _ in range(random.randint(1, 2))],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = random.randint(180, 1825),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(365, 3650),
    )]


def _high_risk_jurisdiction(fake: Faker) -> list[dict]:
    """Route touches a sanctioned / high-risk country (+20 per country hit)."""
    asset   = random.choices(ASSET_TYPES, weights=ASSET_WEIGHTS)[0]
    hr      = random.choice(HIGH_RISK_COUNTRIES)
    safe    = random.choice(SAFE_COUNTRIES)
    origin, dest = (hr, safe) if random.random() > 0.4 else (safe, hr)
    docs    = random.sample(CLEAN_DOCS[asset], k=random.randint(0, 2))
    return [_row(
        amount          = random.uniform(8_000, 180_000),
        asset_type      = asset,
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company()) for _ in range(random.randint(1, 3))],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = random.randint(30, 365),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(30, 730),
    )]


def _tax_haven_routing(fake: Faker) -> list[dict]:
    """Money moves to a known tax haven (+20 per haven hit)."""
    asset  = random.choices(["FIAT", "SECURITIES", "REAL_ESTATE"], weights=[60, 25, 15])[0]
    haven  = random.choice(TAX_HAVENS)
    origin = random.choice(SAFE_COUNTRIES + HIGH_RISK_COUNTRIES[:3])
    docs   = random.sample(CLEAN_DOCS[asset], k=random.randint(1, 2))
    return [_row(
        amount          = random.uniform(25_000, 600_000),
        asset_type      = asset,
        origin          = origin,
        destination     = haven,
        parties         = [_slug(fake.company()) for _ in range(random.randint(1, 4))],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = 365,
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(30, 730),
    )]


def _crypto_mixer(fake: Faker) -> list[dict]:
    """CRYPTO with mixer used → CRYPTO_MIXER risk factor (+25)."""
    origin = random.choice(SAFE_COUNTRIES + HIGH_RISK_COUNTRIES)
    dest   = random.choice(TAX_HAVENS + SAFE_COUNTRIES[:6])
    return [_row(
        amount          = random.uniform(3_000, 95_000),
        asset_type      = "CRYPTO",
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company())],
        documents       = [],
        mixer_used      = True,
        wallet_age_days = random.randint(8, 90),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(14, 365),
    )]


def _young_wallet(fake: Faker) -> list[dict]:
    """CRYPTO wallet age < 7 days → NEW_WALLET risk factor (+25)."""
    origin = random.choice(SAFE_COUNTRIES + HIGH_RISK_COUNTRIES)
    dest   = random.choice(TAX_HAVENS + SAFE_COUNTRIES[:5])
    return [_row(
        amount          = random.uniform(1_000, 75_000),
        asset_type      = "CRYPTO",
        origin          = origin,
        destination     = dest,
        parties         = [],
        documents       = [],
        mixer_used      = False,
        wallet_age_days = random.randint(0, 6),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(1, 60),
    )]


def _darknet(fake: Faker) -> list[dict]:
    """CRYPTO with a darknet market connection → DARKNET_CONNECTION (+25).
    The darknet_market field is not in the CSV schema — it is baked into the
    party name so the document analysis LLM may surface it. The wallet and
    mixer signals still stack."""
    market = random.choice(DARKNET_MARKETS).lower().replace(" ", "_")
    origin = random.choice(HIGH_RISK_COUNTRIES + SAFE_COUNTRIES[:4])
    dest   = random.choice(TAX_HAVENS)
    return [_row(
        amount          = random.uniform(2_000, 60_000),
        asset_type      = "CRYPTO",
        origin          = origin,
        destination     = dest,
        parties         = [f"{market}_wallet", _slug(fake.company())],
        documents       = [],
        mixer_used      = True,
        wallet_age_days = random.randint(0, 5),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(1, 30),
    )]


def _sanctions_hit(fake: Faker) -> list[dict]:
    """Party matches a sanctioned entity → +40, almost certain SAR."""
    asset   = random.choices(ASSET_TYPES, weights=ASSET_WEIGHTS)[0]
    origin  = random.choice(HIGH_RISK_COUNTRIES + SAFE_COUNTRIES[:5])
    dest    = random.choice(TAX_HAVENS + SAFE_COUNTRIES[:5])
    entity  = random.choice(SANCTIONED_ENTITIES)
    extras  = [_slug(fake.company()) for _ in range(random.randint(0, 2))]
    docs    = random.sample(CLEAN_DOCS[asset], k=random.randint(0, 1))
    return [_row(
        amount          = random.uniform(10_000, 300_000),
        asset_type      = asset,
        origin          = origin,
        destination     = dest,
        parties         = [entity] + extras,
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = random.randint(10, 365),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(30, 730),
    )]


def _pep(fake: Faker) -> list[dict]:
    """Customer name contains a PEP keyword → pep_status=True → +35."""
    keyword = random.choice(PEP_KEYWORDS)
    name    = f"{keyword}_{_slug(fake.last_name())}_holdings"
    origin  = random.choice(HIGH_RISK_COUNTRIES + SAFE_COUNTRIES[:5])
    dest    = random.choice(TAX_HAVENS + ["CH", "SG", "AE"])
    asset   = random.choices(["FIAT", "REAL_ESTATE", "SECURITIES"], weights=[50, 30, 20])[0]
    docs    = random.sample(CLEAN_DOCS[asset], k=random.randint(1, 2))
    return [_row(
        amount          = random.uniform(50_000, 750_000),
        asset_type      = asset,
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company()), _slug(fake.company())],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = 365,
        customer_name   = name,
        account_age_days= random.randint(180, 1095),
    )]


def _new_account_edd(fake: Faker) -> list[dict]:
    """account_age_days < 7 → enhanced_due_diligence node fires."""
    asset   = random.choices(ASSET_TYPES, weights=ASSET_WEIGHTS)[0]
    origin  = random.choice(SAFE_COUNTRIES + HIGH_RISK_COUNTRIES[:2])
    dest    = random.choice(SAFE_COUNTRIES + TAX_HAVENS[:3])
    docs    = random.sample(CLEAN_DOCS[asset], k=random.randint(0, 1))
    return [_row(
        amount          = random.uniform(1_000, 65_000),
        asset_type      = asset,
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company())],
        documents       = docs,
        mixer_used      = asset == "CRYPTO" and random.random() > 0.6,
        wallet_age_days = random.randint(0, 10) if asset == "CRYPTO" else 365,
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(0, 6),
    )]


def _large_fiat(fake: Faker) -> list[dict]:
    """amount > 100,000 → geographic_risk_assessment node fires."""
    origin = random.choice(SAFE_COUNTRIES + HIGH_RISK_COUNTRIES[:3])
    dest   = random.choice(SAFE_COUNTRIES + TAX_HAVENS)
    docs   = random.sample(CLEAN_DOCS["FIAT"], k=random.randint(1, 3))
    return [_row(
        amount          = random.uniform(100_001, 2_500_000),
        asset_type      = "FIAT",
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company()) for _ in range(random.randint(2, 5))],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = 365,
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(90, 2190),
    )]


def _shell_company(fake: Faker) -> list[dict]:
    """Document names hint at TBML / shell company → document_analysis LLM
    is likely to return SHELL_COMPANY, PHANTOM_SHIPMENT, etc. codes (+15 each)."""
    origin = random.choice(HIGH_RISK_COUNTRIES + SAFE_COUNTRIES[:4])
    dest   = random.choice(TAX_HAVENS + SAFE_COUNTRIES[:3])
    docs   = random.sample(SUSPICIOUS_DOCS, k=random.randint(1, 2))
    return [_row(
        amount          = random.uniform(20_000, 400_000),
        asset_type      = "FIAT",
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company()), _slug(fake.company())],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = 365,
        customer_name   = f"shell_{_slug(fake.company())}",
        account_age_days= random.randint(14, 365),
    )]


def _structuring(fake: Faker, customer_name: str) -> list[dict]:
    """3–5 transactions just under $10,000 from the same customer.
    Stored individually in the DB; the SQL query
    'Find customers with multiple transactions totalling over $10,000'
    will surface these clusters even though per-row detection requires history."""
    count   = random.randint(3, 5)
    origin  = random.choice(SAFE_COUNTRIES)
    dest    = random.choice([c for c in SAFE_COUNTRIES if c != origin])
    party   = _slug(fake.company())
    age     = random.randint(365, 2190)
    return [
        _row(
            amount          = random.uniform(9_100, 9_950),
            asset_type      = "FIAT",
            origin          = origin,
            destination     = dest,
            parties         = [party],
            documents       = random.sample(CLEAN_DOCS["FIAT"], k=random.randint(0, 1)),
            mixer_used      = False,
            wallet_age_days = 365,
            customer_name   = customer_name,
            account_age_days= age,
        )
        for _ in range(count)
    ]


def _mixed_high_risk(fake: Faker) -> list[dict]:
    """CRYPTO + mixer + high-risk country + young wallet — maximum signal stack.
    Expected score: HIGH_RISK(+20) + CRYPTO_MIXER(+25) + NEW_WALLET(+25) ≥ 65 → SAR."""
    origin = random.choice(HIGH_RISK_COUNTRIES)
    dest   = random.choice(TAX_HAVENS)
    extras = [random.choice(SANCTIONED_ENTITIES)] if random.random() > 0.6 else []
    return [_row(
        amount          = random.uniform(5_000, 95_000),
        asset_type      = "CRYPTO",
        origin          = origin,
        destination     = dest,
        parties         = extras,
        documents       = [],
        mixer_used      = True,
        wallet_age_days = random.randint(0, 5),
        customer_name   = _slug(fake.company()),
        account_age_days= random.randint(3, 45),
    )]


def _real_estate_layering(fake: Faker) -> list[dict]:
    """High-value real estate routed through a haven — classic layering pattern."""
    origin = random.choice(HIGH_RISK_COUNTRIES + SAFE_COUNTRIES[:3])
    dest   = random.choice(TAX_HAVENS)
    docs   = random.sample(CLEAN_DOCS["REAL_ESTATE"] + SUSPICIOUS_DOCS[:2], k=random.randint(1, 2))
    return [_row(
        amount          = random.uniform(200_000, 5_000_000),
        asset_type      = "REAL_ESTATE",
        origin          = origin,
        destination     = dest,
        parties         = [_slug(fake.company()), _slug(fake.company())],
        documents       = docs,
        mixer_used      = False,
        wallet_age_days = 365,
        customer_name   = f"{_slug(fake.last_name())}_property_holdings",
        account_age_days= random.randint(30, 365),
    )]


# ── Scenario registry ──────────────────────────────────────────────────────────
# (name, weight, generator)
# Weights are relative; structuring is handled separately as it yields clusters.

SCENARIOS: list[tuple[str, float, object]] = [
    ("clean",                   22.0, _clean),
    ("high_risk_jurisdiction",  13.0, _high_risk_jurisdiction),
    ("tax_haven_routing",       11.0, _tax_haven_routing),
    ("large_fiat",               9.0, _large_fiat),
    ("crypto_mixer",             8.0, _crypto_mixer),
    ("young_wallet",             6.0, _young_wallet),
    ("sanctions_hit",            6.0, _sanctions_hit),
    ("new_account_edd",          6.0, _new_account_edd),
    ("pep",                      5.0, _pep),
    ("shell_company",            5.0, _shell_company),
    ("mixed_high_risk",          4.0, _mixed_high_risk),
    ("darknet",                  3.0, _darknet),
    ("real_estate_layering",     2.0, _real_estate_layering),
    # structuring uses the remaining weight and generates row clusters
    ("structuring",             10.0, None),
]

_NAMES   = [s[0] for s in SCENARIOS]
_WEIGHTS = [s[1] for s in SCENARIOS]
_FN_MAP  = {s[0]: s[2] for s in SCENARIOS if s[2] is not None}


# ── Generator ──────────────────────────────────────────────────────────────────

def generate(n: int, seed: int) -> tuple[list[dict], dict[str, int]]:
    fake = Faker()
    Faker.seed(seed)
    random.seed(seed)

    # Pre-build a pool of structuring customer names so clusters stay consistent
    structuring_pool = [
        f"structuring_{_slug(fake.last_name())}_{i:03d}"
        for i in range(40)
    ]

    rows: list[dict]          = []
    counts: dict[str, int]    = defaultdict(int)

    while len(rows) < n:
        scenario = random.choices(_NAMES, weights=_WEIGHTS)[0]

        if scenario == "structuring":
            customer  = random.choice(structuring_pool)
            new_rows  = _structuring(fake, customer)
        else:
            new_rows  = _FN_MAP[scenario](fake)

        rows.extend(new_rows)
        counts[scenario] += len(new_rows)

    # Trim to exact requested count
    rows = rows[:n]

    return rows, dict(counts)


# ── CSV output ─────────────────────────────────────────────────────────────────

FIELDNAMES = [
    "amount", "asset_type", "origin_country", "destination_country",
    "parties", "documents", "mixer_used", "wallet_age_days",
    "customer_name", "account_age_days",
]


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


# ── CLI ────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="generate_data",
        description="Generate synthetic AML transaction CSV data using Faker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  uv run python generate_data.py                         # 500 rows → data/transactions.csv
  uv run python generate_data.py -n 1000 -o data/big.csv
  uv run python generate_data.py -n 200 --seed 42       # reproducible output
        """,
    )
    parser.add_argument(
        "-n", "--rows",
        type=int,
        default=500,
        metavar="N",
        help="Number of rows to generate (default: 500)",
    )
    parser.add_argument(
        "-o", "--output",
        default="data/transactions.csv",
        metavar="FILE",
        help="Output CSV file (default: data/transactions.csv)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=0,
        metavar="INT",
        help="Random seed for reproducibility (default: 0)",
    )
    args = parser.parse_args()

    console.rule("[bold]Autolytica Synthetic Data Generator[/bold]")
    console.print(f"  Rows    {args.rows}")
    console.print(f"  Output  {args.output}")
    console.print(f"  Seed    {args.seed}\n")

    rows, counts = generate(args.rows, args.seed)

    out = Path(args.output)
    write_csv(rows, out)

    # ── Summary table ──────────────────────────────────────────────────────────
    table = Table(title="Scenario Distribution", show_header=True, header_style="bold")
    table.add_column("Scenario", style="bold")
    table.add_column("Rows", justify="right")
    table.add_column("Share", justify="right")
    table.add_column("Expected Pipeline Path / Signal")

    PATH_NOTES = {
        "clean":                  "document_check → behavior_check (low risk)",
        "high_risk_jurisdiction": "geo_analysis → HIGH_RISK_* factors (+20 each)",
        "tax_haven_routing":      "geo_analysis → TAX_HAVEN_* factors (+20 each)",
        "large_fiat":             "amount > $100k → geographic_risk_assessment",
        "crypto_mixer":           "crypto_analysis → CRYPTO_MIXER (+25)",
        "young_wallet":           "crypto_analysis → NEW_WALLET (+25)",
        "sanctions_hit":          "sanctions_check → +40 per entity → SAR",
        "new_account_edd":        "account_age < 7d → enhanced_due_diligence",
        "pep":                    "pep_check → pep_status=True (+35)",
        "shell_company":          "document_analysis → SHELL_COMPANY / PHANTOM_SHIPMENT (+15 each)",
        "mixed_high_risk":        "CRYPTO+mixer+HR+young wallet → stacked ≥ 65 → SAR",
        "darknet":                "crypto_analysis → CRYPTO_MIXER+NEW_WALLET (+25+25)",
        "real_estate_layering":   "geo_analysis + document_analysis → layering signals",
        "structuring":            "stored as cluster; SQL: multi-tx-same-customer pattern",
    }

    total = sum(counts.values())
    for name, weight, _ in SCENARIOS:
        c = counts.get(name, 0)
        if c == 0:
            continue
        pct = f"{c / total * 100:.1f}%"
        table.add_row(name, str(c), pct, PATH_NOTES.get(name, ""))

    console.print(table)
    console.print(f"\n[green bold]✓ {total} rows written → {out.resolve()}[/green bold]")
    console.print(
        "\n[dim]Feed this file into the pipeline:[/dim]\n"
        f"  uv run python ingest.py {out} --output data/results.csv\n"
    )


if __name__ == "__main__":
    main()

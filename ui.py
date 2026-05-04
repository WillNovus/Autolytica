"""
Autolytica — Gradio UI
Four tabs: Screen Transaction | SQL Investigation | Full Analysis | Case History
"""

import datetime
import json

import gradio as gr
import pandas as pd
from loguru import logger

# ── Country / asset options ────────────────────────────────────────────────────

COUNTRIES = [
    ("🇺🇸 US", "US"), ("🇬🇧 GB", "GB"), ("🇩🇪 DE", "DE"), ("🇫🇷 FR", "FR"),
    ("🇯🇵 JP", "JP"), ("🇨🇳 CN", "CN"), ("🇮🇳 IN", "IN"), ("🇧🇷 BR", "BR"),
    ("🇦🇺 AU", "AU"), ("🇨🇦 CA", "CA"), ("🇨🇭 CH", "CH"), ("🇸🇬 SG", "SG"),
    ("🇭🇰 HK", "HK"), ("🇳🇱 NL", "NL"), ("🇮🇪 IE", "IE"), ("🇱🇺 LU", "LU"),
    # High-risk
    ("⚠️ RU — Russia", "RU"), ("⚠️ IR — Iran", "IR"), ("⚠️ KP — North Korea", "KP"),
    ("⚠️ SY — Syria", "SY"), ("⚠️ CU — Cuba", "CU"), ("⚠️ MM — Myanmar", "MM"),
    # Tax havens
    ("🏝️ KY — Cayman Islands", "KY"), ("🏝️ VG — British Virgin Islands", "VG"),
    ("🏝️ BM — Bermuda", "BM"), ("🏝️ PA — Panama", "PA"),
    ("🏝️ MT — Malta", "MT"), ("🏝️ AE — UAE", "AE"),
]
COUNTRY_CODES = [c[1] for c in COUNTRIES]
COUNTRY_LABELS = [c[0] for c in COUNTRIES]
LABEL_TO_CODE = dict(COUNTRIES)

ASSET_TYPES = ["FIAT", "CRYPTO", "SECURITIES", "REAL_ESTATE"]

EXAMPLE_QUESTIONS = [
    "Show all transactions flagged for structuring in the last 30 days",
    "Which customers have the highest average risk scores?",
    "Show all SAR-filed cases involving PEP customers",
    "What is the transaction volume from high-risk countries this month?",
    "Find customers with multiple transactions in a single day totalling over $10,000",
    "Show all crypto transactions with sanctions hits in the last 90 days",
    "What are the top origin-to-destination corridors for high-risk transactions?",
    "Show cases pending human review ordered by risk score",
    "How many cases were filed as SARs versus sent for human review last week?",
]

# ── Formatting helpers ─────────────────────────────────────────────────────────

def _risk_color(score: int) -> str:
    if score >= 65:
        return "#ef4444"
    if score >= 35:
        return "#f59e0b"
    return "#22c55e"


def _risk_label(score: int) -> str:
    if score >= 65:
        return "HIGH RISK"
    if score >= 35:
        return "MEDIUM RISK"
    return "LOW RISK"


def render_risk_score(score: int) -> str:
    color = _risk_color(score)
    label = _risk_label(score)
    pct = score
    return f"""
<div style="text-align:center; padding:24px 16px; border-radius:14px;
            background:#ffffff; border:2px solid {color};
            box-shadow:0 2px 12px {color}22">
  <div style="font-size:72px; font-weight:900; color:{color}; line-height:1">{score}</div>
  <div style="font-size:11px; color:{color}; letter-spacing:4px;
              margin-top:6px; font-weight:700">{label}</div>
  <div style="background:#e2e8f0; border-radius:99px; height:6px; margin-top:14px; overflow:hidden">
    <div style="background:{color}; width:{pct}%; height:6px;
                border-radius:99px; transition:width 0.6s ease"></div>
  </div>
  <div style="color:#94a3b8; font-size:11px; margin-top:6px">{pct} / 100</div>
</div>"""


def render_decision_path(path: list) -> str:
    if not path:
        return "<span style='color:#94a3b8'>No path recorded</span>"
    steps = "".join(
        f'<span style="background:#f1f5f9; color:#475569; padding:3px 10px;'
        f'border-radius:99px; font-size:12px; white-space:nowrap; border:1px solid #e2e8f0">{s}</span>'
        f'<span style="color:#cbd5e1; margin:0 2px">›</span>'
        for s in path
    )
    return f'<div style="display:flex; flex-wrap:wrap; gap:4px; align-items:center">{steps}</div>'


def render_tags(items: list, bg: str, fg: str, border: str = "") -> str:
    if not items:
        return "<span style='color:#94a3b8; font-size:13px'>None</span>"
    border_style = f"border:1px solid {border};" if border else ""
    tags = "".join(
        f'<span style="background:{bg}; color:{fg}; {border_style} padding:3px 10px;'
        f'border-radius:99px; font-size:12px; margin:2px; display:inline-block">{i}</span>'
        for i in sorted(set(items))
    )
    return f'<div style="display:flex; flex-wrap:wrap; gap:4px">{tags}</div>'


def render_status(status: str, case_id: str, db_id) -> str:
    if status == "SAR_FILED":
        color, icon = "#dc2626", "🚨"
    elif status == "PENDING_REVIEW":
        color, icon = "#d97706", "⏳"
    else:
        color, icon = "#64748b", "ℹ️"

    db_badge = (
        f'<span style="background:#f1f5f9; color:#64748b; padding:2px 8px;'
        f'border-radius:6px; font-size:11px; margin-left:8px; border:1px solid #e2e8f0">DB #{db_id}</span>'
        if db_id else ""
    )
    return (
        f'<div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap">'
        f'<span style="background:{color}11; color:{color}; padding:5px 14px;'
        f'border-radius:8px; font-weight:700; border:1px solid {color}44">'
        f'{icon} {status or "N/A"}</span>'
        f'<span style="color:#64748b; font-size:12px">Case: {case_id or "N/A"}</span>'
        f'{db_badge}</div>'
    )


def render_evidence(evidence: list) -> str:
    if not evidence:
        return "<span style='color:#94a3b8; font-size:13px'>No corroborating evidence (risk score below threshold or first occurrence)</span>"
    parts = []
    for block in evidence:
        rows_html = ""
        for row in block.get("rows", [])[:5]:
            row_str = json.dumps(row, default=str) if isinstance(row, dict) else str(row)
            rows_html += (
                f'<div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px;'
                f'padding:6px 10px; margin:3px 0; font-family:monospace; font-size:11px; color:#475569">'
                f'{row_str}</div>'
            )
        parts.append(
            f'<div style="margin-bottom:12px">'
            f'<div style="color:#4f46e5; font-size:12px; font-weight:700;'
            f'margin-bottom:4px">📊 {block["label"]}</div>'
            f'{rows_html}</div>'
        )
    return "".join(parts)


# ── Callbacks ──────────────────────────────────────────────────────────────────

def cb_screen(amount, asset_type, origin_label, destination_label,
              parties, mixer_used, wallet_age,
              customer_name, account_age, documents):
    try:
        from autolytica.graph import screen_transaction

        origin = LABEL_TO_CODE.get(origin_label, origin_label)
        destination = LABEL_TO_CODE.get(destination_label, destination_label)

        transaction = {
            "id": f"TXN-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            "amount": float(amount),
            "asset_type": asset_type,
            "origin_country": origin,
            "destination_country": destination,
            "parties": [p.strip() for p in parties.split(",") if p.strip()],
            "timestamp": datetime.datetime.now(),
            "documents": [d.strip() for d in documents.split(",") if d.strip()],
        }
        if asset_type == "CRYPTO":
            transaction["crypto_details"] = {
                "mixer_used": mixer_used,
                "wallet_age_days": int(wallet_age or 30),
                "darknet_market": None,
            }

        customer = {
            "name": customer_name,
            "account_age_days": int(account_age),
            "transaction_history": [],
        }

        result = screen_transaction(transaction, customer)

        return (
            render_risk_score(result["risk_score"]),
            render_status(result.get("reporting_status"), result.get("case_id"), result.get("db_record_id")),
            render_decision_path(result.get("decision_path", [])),
            render_tags(result.get("alerts", []), "#fef2f2", "#dc2626", "#fecaca"),
            render_tags(result.get("risk_factors", []), "#eef2ff", "#4f46e5", "#c7d2fe"),
            render_evidence(result.get("corroborating_evidence") or []),
        )
    except Exception as e:
        logger.error(f"Screen callback error: {e}")
        err = f'<span style="color:#ef4444">Error: {e}</span>'
        return render_risk_score(0), err, err, err, err, str(e)


def cb_query(question):
    if not question or not question.strip():
        return "", "", "", gr.update(value=pd.DataFrame())
    try:
        from autolytica.graph import query_cases

        result = query_cases(question.strip())

        if result.get("error"):
            return (
                f"Error: {result['error']}",
                "",
                f"Cache: {'HIT' if result.get('cache_hit') else 'MISS'} | "
                f"Iterations: {result.get('iterations', 0)}",
                gr.update(value=pd.DataFrame()),
            )

        sql = result.get("sql_query", "")

        # Convert SQLAlchemy rows to DataFrame
        rows = result.get("query_result")
        if rows and not isinstance(rows, str):
            try:
                df = pd.DataFrame([dict(r._mapping) for r in rows])
            except Exception:
                df = pd.DataFrame({"result": [str(r) for r in rows]})
        else:
            df = pd.DataFrame()

        meta = (
            f"⏱ {result.get('execution_time_ms', 0):.1f}ms  |  "
            f"💾 Cache: {'HIT' if result.get('cache_hit') else 'MISS'}  |  "
            f"🔄 Iterations: {result.get('iterations', 0)}  |  "
            f"📋 Tables: {', '.join(result.get('relevant_tables') or [])}"
        )
        return sql, result.get("plan", ""), meta, gr.update(value=df)

    except Exception as e:
        logger.error(f"Query callback error: {e}")
        return str(e), "", "Error", gr.update(value=pd.DataFrame())


def cb_full(amount, asset_type, origin_label, destination_label,
            parties, mixer_used, wallet_age,
            customer_name, account_age, documents, question):
    try:
        from autolytica.graph import full_analysis

        origin = LABEL_TO_CODE.get(origin_label, origin_label)
        destination = LABEL_TO_CODE.get(destination_label, destination_label)

        transaction = {
            "id": f"TXN-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            "amount": float(amount),
            "asset_type": asset_type,
            "origin_country": origin,
            "destination_country": destination,
            "parties": [p.strip() for p in parties.split(",") if p.strip()],
            "timestamp": datetime.datetime.now(),
            "documents": [d.strip() for d in documents.split(",") if d.strip()],
        }
        if asset_type == "CRYPTO":
            transaction["crypto_details"] = {
                "mixer_used": mixer_used,
                "wallet_age_days": int(wallet_age or 30),
                "darknet_market": None,
            }

        customer = {
            "name": customer_name,
            "account_age_days": int(account_age),
            "transaction_history": [],
        }

        result = full_analysis(transaction, customer, question.strip() if question else None)

        aml_md = (
            f"**Risk Score:** {result['risk_score']}/100  |  "
            f"**Status:** {result.get('reporting_status', 'N/A')}  |  "
            f"**Case:** {result.get('case_id', 'N/A')}\n\n"
            f"**Path:** {' → '.join(result.get('decision_path', []))}\n\n"
            f"**Alerts:** {', '.join(set(result.get('alerts', []))) or 'None'}\n\n"
            f"**Risk Factors:** {', '.join(list(set(result.get('risk_factors', [])))[:10]) or 'None'}"
        )

        sql_out = result.get("sql_query", "No SQL query executed")
        preview = result.get("result_preview", "No SQL results")

        rows = result.get("query_result")
        if rows and not isinstance(rows, str):
            try:
                df = pd.DataFrame([dict(r._mapping) for r in rows])
            except Exception:
                df = pd.DataFrame({"result": [str(r) for r in rows]})
        else:
            df = pd.DataFrame()

        return (
            render_risk_score(result["risk_score"]),
            aml_md,
            sql_out,
            gr.update(value=df),
        )
    except Exception as e:
        logger.error(f"Full analysis callback error: {e}")
        return render_risk_score(0), f"Error: {e}", "", gr.update(value=pd.DataFrame())


def cb_history():
    try:
        from autolytica.db.manager import DatabaseManager

        db = DatabaseManager()
        rows, err, _ = db.execute_query("""
            SELECT case_id, customer_name, amount, asset_type,
                   origin_country, destination_country,
                   risk_score, reporting_status, pep_status, sar_filed,
                   screened_at
            FROM aml_cases
            ORDER BY screened_at DESC
            LIMIT 200
        """)
        db.close()

        if err or not rows:
            return gr.update(value=pd.DataFrame()), "No cases found or database empty."

        df = pd.DataFrame([dict(r._mapping) for r in rows])
        df["pep_status"] = df["pep_status"].map({1: "Yes", 0: "No"})
        df["sar_filed"] = df["sar_filed"].map({1: "Yes", 0: "No"})

        total = len(df)
        sar_count = (df["sar_filed"] == "Yes").sum()
        avg_risk = df["risk_score"].mean()
        high_risk = (df["risk_score"] >= 65).sum()

        stats = (
            f"**{total}** total cases  |  "
            f"**{sar_count}** SARs filed  |  "
            f"**{high_risk}** high-risk (≥65)  |  "
            f"Avg risk score: **{avg_risk:.1f}**"
        )
        return gr.update(value=df), stats

    except Exception as e:
        logger.error(f"History callback error: {e}")
        return gr.update(value=pd.DataFrame()), f"Error: {e}"


# ── Pre-fill helpers ───────────────────────────────────────────────────────────

DEMO_HIGH_RISK = {
    "amount": 95000,
    "asset_type": "CRYPTO",
    "origin": "⚠️ RU — Russia",
    "destination": "🏝️ KY — Cayman Islands",
    "parties": "narcotics_cartel_xyz, shell_co_ltd",
    "mixer_used": True,
    "wallet_age": 3,
    "customer_name": "offshore_minister_holdings",
    "account_age": 14,
    "documents": "invoice_001.pdf",
}

DEMO_STANDARD = {
    "amount": 5000,
    "asset_type": "FIAT",
    "origin": "🇺🇸 US",
    "destination": "🇬🇧 GB",
    "parties": "acme_corp",
    "mixer_used": False,
    "wallet_age": 365,
    "customer_name": "john_smith_enterprises",
    "account_age": 730,
    "documents": "",
}


# ── Layout ─────────────────────────────────────────────────────────────────────

def build_ui():
    with gr.Blocks(title="Autolytica — AML Intelligence") as demo:

        gr.Markdown(
            """
# ⚡ Autolytica
### AML-SQL Intelligence Layer
_LangGraph · DeepSeek · ChromaDB · SQLite_
---
            """
        )

        with gr.Tabs():

            # ══════════════════════════════════════════════════════════════════
            # TAB 1 — SCREEN TRANSACTION
            # ══════════════════════════════════════════════════════════════════
            with gr.TabItem("🔍  Screen Transaction"):
                gr.Markdown("Submit a transaction to run it through the full AML screening pipeline.")

                with gr.Row():

                    # ── Inputs (left) ─────────────────────────────────────────
                    with gr.Column(scale=1):
                        gr.Markdown("#### Transaction")
                        s_amount = gr.Number(label="Amount (USD)", value=50000, minimum=0)
                        s_asset = gr.Dropdown(
                            label="Asset Type", choices=ASSET_TYPES, value="FIAT"
                        )
                        s_origin = gr.Dropdown(
                            label="Origin Country",
                            choices=COUNTRY_LABELS,
                            value="🇺🇸 US",
                        )
                        s_dest = gr.Dropdown(
                            label="Destination Country",
                            choices=COUNTRY_LABELS,
                            value="🇬🇧 GB",
                        )
                        s_parties = gr.Textbox(
                            label="Transaction Parties (comma-separated)",
                            placeholder="e.g. acme_corp, another_entity",
                            lines=1,
                        )
                        s_docs = gr.Textbox(
                            label="Documents (comma-separated filenames)",
                            placeholder="invoice.pdf, shipping_manifest.pdf",
                            lines=1,
                        )

                        with gr.Accordion("Crypto Details", open=False) as crypto_accordion:
                            s_mixer = gr.Checkbox(label="Mixer / Tumbler Used", value=False)
                            s_wallet_age = gr.Number(
                                label="Wallet Age (days)", value=365, minimum=0
                            )

                        gr.Markdown("#### Customer")
                        s_cust_name = gr.Textbox(
                            label="Customer / Entity Name",
                            placeholder="e.g. john_smith_ltd",
                            value="john_smith_ltd",
                        )
                        s_acct_age = gr.Number(
                            label="Account Age (days)", value=365, minimum=0
                        )

                        with gr.Row():
                            btn_demo_high = gr.Button("Load High-Risk Demo", variant="secondary", size="sm")
                            btn_demo_std = gr.Button("Load Standard Demo", variant="secondary", size="sm")

                        btn_screen = gr.Button("Run AML Screen", variant="primary", size="lg")

                    # ── Results (right) ────────────────────────────────────────
                    with gr.Column(scale=1):
                        gr.Markdown("#### Results")

                        s_score_html = gr.HTML(
                            value=render_risk_score(0),
                            label="Risk Score",
                            elem_classes=["risk-panel"],
                        )
                        s_status_html = gr.HTML(label="Status / Case ID")
                        gr.Markdown("**Decision Path**")
                        s_path_html = gr.HTML()
                        gr.Markdown("**Triggered Alerts**")
                        s_alerts_html = gr.HTML()
                        gr.Markdown("**Risk Factors**")
                        s_factors_html = gr.HTML()
                        gr.Markdown("**Corroborating Evidence** _(SAR enrichment, risk ≥ 65)_")
                        s_evidence_html = gr.HTML()

                # Wire demo loaders
                btn_demo_high.click(
                    fn=lambda: (
                        DEMO_HIGH_RISK["amount"], DEMO_HIGH_RISK["asset_type"],
                        DEMO_HIGH_RISK["origin"], DEMO_HIGH_RISK["destination"],
                        DEMO_HIGH_RISK["parties"], DEMO_HIGH_RISK["mixer_used"],
                        DEMO_HIGH_RISK["wallet_age"], DEMO_HIGH_RISK["customer_name"],
                        DEMO_HIGH_RISK["account_age"], DEMO_HIGH_RISK["documents"],
                    ),
                    outputs=[s_amount, s_asset, s_origin, s_dest, s_parties,
                             s_mixer, s_wallet_age, s_cust_name, s_acct_age, s_docs],
                )
                btn_demo_std.click(
                    fn=lambda: (
                        DEMO_STANDARD["amount"], DEMO_STANDARD["asset_type"],
                        DEMO_STANDARD["origin"], DEMO_STANDARD["destination"],
                        DEMO_STANDARD["parties"], DEMO_STANDARD["mixer_used"],
                        DEMO_STANDARD["wallet_age"], DEMO_STANDARD["customer_name"],
                        DEMO_STANDARD["account_age"], DEMO_STANDARD["documents"],
                    ),
                    outputs=[s_amount, s_asset, s_origin, s_dest, s_parties,
                             s_mixer, s_wallet_age, s_cust_name, s_acct_age, s_docs],
                )
                btn_screen.click(
                    fn=cb_screen,
                    inputs=[s_amount, s_asset, s_origin, s_dest, s_parties,
                            s_mixer, s_wallet_age, s_cust_name, s_acct_age, s_docs],
                    outputs=[s_score_html, s_status_html, s_path_html,
                             s_alerts_html, s_factors_html, s_evidence_html],
                )

            # ══════════════════════════════════════════════════════════════════
            # TAB 2 — SQL INVESTIGATION
            # ══════════════════════════════════════════════════════════════════
            with gr.TabItem("💬  SQL Investigation"):
                gr.Markdown(
                    "Ask any natural language question about the AML cases database. "
                    "The DRGC pipeline decomposes your question, retrieves relevant schema, "
                    "generates SQL, executes it, and self-corrects on error."
                )

                with gr.Row():
                    q_input = gr.Textbox(
                        label="Investigation Question",
                        placeholder="e.g. Show all crypto transactions with sanctions hits in the last 90 days",
                        lines=2,
                        scale=5,
                    )
                    q_btn = gr.Button("Investigate", variant="primary", scale=1, min_width=120)

                gr.Markdown("**Example questions — click to load:**")
                with gr.Row(equal_height=True):
                    for i, ex in enumerate(EXAMPLE_QUESTIONS[:4]):
                        btn = gr.Button(ex, size="sm", variant="secondary")
                        btn.click(fn=lambda q=ex: q, outputs=q_input)

                with gr.Row(equal_height=True):
                    for ex in EXAMPLE_QUESTIONS[4:]:
                        btn = gr.Button(ex, size="sm", variant="secondary")
                        btn.click(fn=lambda q=ex: q, outputs=q_input)

                q_meta = gr.Markdown(value="")

                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("**Generated SQL**")
                        q_sql = gr.Code(
                            language="sql",
                            label="SQL Query",
                            interactive=False,
                        )
                        gr.Markdown("**Logical Plan**")
                        q_plan = gr.Textbox(
                            label="Plan",
                            lines=5,
                            interactive=False,
                        )
                    with gr.Column(scale=1):
                        gr.Markdown("**Results**")
                        q_table = gr.DataFrame(
                            label="Query Results",
                            interactive=False,
                            wrap=True,
                        )

                q_btn.click(
                    fn=cb_query,
                    inputs=[q_input],
                    outputs=[q_sql, q_plan, q_meta, q_table],
                )
                q_input.submit(
                    fn=cb_query,
                    inputs=[q_input],
                    outputs=[q_sql, q_plan, q_meta, q_table],
                )

            # ══════════════════════════════════════════════════════════════════
            # TAB 3 — FULL ANALYSIS
            # ══════════════════════════════════════════════════════════════════
            with gr.TabItem("⚡  Full Analysis"):
                gr.Markdown(
                    "Screen a transaction **and** run a SQL investigation in one graph execution. "
                    "The AML result is persisted first, then immediately available to the SQL query."
                )

                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("#### Transaction + Customer")
                        f_amount = gr.Number(label="Amount (USD)", value=50000)
                        f_asset = gr.Dropdown(label="Asset Type", choices=ASSET_TYPES, value="FIAT")
                        f_origin = gr.Dropdown(label="Origin Country", choices=COUNTRY_LABELS, value="🇺🇸 US")
                        f_dest = gr.Dropdown(label="Destination Country", choices=COUNTRY_LABELS, value="🇬🇧 GB")
                        f_parties = gr.Textbox(label="Parties", placeholder="entity_a, entity_b", lines=1)
                        f_mixer = gr.Checkbox(label="Crypto Mixer Used", value=False)
                        f_wallet_age = gr.Number(label="Wallet Age (days)", value=365)
                        f_cust_name = gr.Textbox(label="Customer Name", value="client_entity")
                        f_acct_age = gr.Number(label="Account Age (days)", value=365)
                        f_docs = gr.Textbox(label="Documents", placeholder="invoice.pdf", lines=1)

                        gr.Markdown("#### Follow-up Investigation Question _(optional)_")
                        f_question = gr.Textbox(
                            label="SQL Question",
                            placeholder="e.g. Show all prior cases for this customer",
                            lines=2,
                        )
                        f_btn = gr.Button("Run Full Analysis", variant="primary", size="lg")

                    with gr.Column(scale=1):
                        gr.Markdown("#### AML Result")
                        f_score_html = gr.HTML(value=render_risk_score(0))
                        f_aml_md = gr.Markdown()
                        gr.Markdown("#### SQL Investigation")
                        f_sql = gr.Code(language="sql", label="Generated SQL", interactive=False)
                        f_table = gr.DataFrame(label="SQL Results", interactive=False, wrap=True)

                f_btn.click(
                    fn=cb_full,
                    inputs=[f_amount, f_asset, f_origin, f_dest, f_parties,
                            f_mixer, f_wallet_age, f_cust_name, f_acct_age,
                            f_docs, f_question],
                    outputs=[f_score_html, f_aml_md, f_sql, f_table],
                )

            # ══════════════════════════════════════════════════════════════════
            # TAB 4 — CASE HISTORY
            # ══════════════════════════════════════════════════════════════════
            with gr.TabItem("📋  Case History"):
                gr.Markdown(
                    "All screened transactions persisted in the local SQLite database. "
                    "Every row here is queryable via the SQL Investigation tab."
                )

                with gr.Row():
                    h_refresh_btn = gr.Button("🔄 Refresh", variant="primary", size="sm")
                    h_stats = gr.Markdown(value="_No data yet — run a screen first._")

                h_table = gr.DataFrame(
                    label="AML Cases",
                    interactive=False,
                    wrap=False,
                )

                h_refresh_btn.click(
                    fn=cb_history,
                    outputs=[h_table, h_stats],
                )
                # Auto-load on tab select via a small trick — load on render
                demo.load(fn=cb_history, outputs=[h_table, h_stats])

    return demo


# ── Entrypoint ─────────────────────────────────────────────────────────────────

def main():
    from autolytica.db.schema import init_db
    from autolytica.sql.tools.vector_store import few_shot_retriever

    init_db()
    few_shot_retriever.seed_aml_examples()

    theme = gr.themes.Soft(
        primary_hue="indigo",
        secondary_hue="slate",
        neutral_hue="slate",
        font=gr.themes.GoogleFont("Inter"),
    )

    app = build_ui()
    app.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        theme=theme,
        css="""
        footer { display:none !important; }
        .tab-nav button { font-size:13px; font-weight:600; letter-spacing:0.5px; }
        .risk-panel { min-height:170px; }
        """,
    )


if __name__ == "__main__":
    main()

"""
AML pipeline nodes — adapted from Langgraph_AML_Detection with DeepSeek as LLM.

All async calls from the original are made synchronous here; LangGraph handles
async graph execution separately via ainvoke() if needed.
"""

import datetime
import hashlib
import json
import re
import statistics
from typing import List

from langchain_core.prompts import ChatPromptTemplate
from loguru import logger

from autolytica.config import settings
from autolytica.llm import get_llm
from autolytica.state import AutolyticaState

# ── Risk configuration ─────────────────────────────────────────────────────────

HIGH_RISK_COUNTRIES = ["IR", "KP", "SY", "CU", "MM", "RU"]
TAX_HAVENS = ["KY", "VG", "BM", "PA", "MT", "AE"]
SANCTIONED_ENTITIES = [
    "narcotics_cartel_xyz",
    "terror_group_abc",
    "sanctioned_russian_bank",
]
DARKNET_MARKETS = ["AlphaMarket", "Dark0d3", "Hydra"]

# ── Helpers ────────────────────────────────────────────────────────────────────


def _path(state: AutolyticaState, step: str) -> dict:
    return {"decision_path": state.get("decision_path", []) + [step]}


def generate_case_id() -> str:
    return hashlib.sha256(str(datetime.datetime.now()).encode()).hexdigest()[:12]


def _check_pep(name: str) -> bool:
    return any(k in name.lower() for k in ["gov", "minister", "official"])


def _check_sanctions(entities: List[str]) -> List[str]:
    lower = [s.lower() for s in SANCTIONED_ENTITIES]
    return [e for e in entities if any(s in e.lower() for s in lower)]


# ── AML nodes ─────────────────────────────────────────────────────────────────


def initial_screening(state: AutolyticaState) -> dict:
    return _path(state, "start")


def document_analysis(state: AutolyticaState) -> dict:
    path = _path(state, "document_analysis")
    if not state.get("documents"):
        return {**path, "alerts": state.get("alerts", []) + ["MISSING_DOCUMENTS"]}

    _VALID_DOC_CODES = {
        "INVOICE_MISMATCH", "PHANTOM_SHIPMENT", "PROHIBITED_GOODS",
        "SHELL_COMPANY", "DARKNET_CONNECTION", "TRADE_BASED_LAUNDERING",
    }
    prompt = ChatPromptTemplate.from_messages([
        ("system", (
            "Analyze these documents for AML risks. "
            "Respond with ONLY a comma-separated list of applicable codes from:\n"
            "INVOICE_MISMATCH, PHANTOM_SHIPMENT, PROHIBITED_GOODS, "
            "SHELL_COMPANY, DARKNET_CONNECTION, TRADE_BASED_LAUNDERING\n"
            "If none apply, respond with NONE."
        )),
        ("user", "Documents: {documents}"),
    ])
    response = (prompt | get_llm()).invoke({"documents": str(state["documents"])})
    raw_codes = re.findall(r"\b[A-Z][A-Z_]{3,}\b", response.content)
    codes = [c for c in raw_codes if c in _VALID_DOC_CODES]

    return {
        **path,
        "llm_analysis": {**state.get("llm_analysis", {}), "document_risks": codes},
        "risk_factors": state.get("risk_factors", []) + codes,
    }


def geographic_risk_assessment(state: AutolyticaState) -> dict:
    path = _path(state, "geo_analysis")
    tx = state["transaction"]
    locations = (
        [tx["origin_country"], tx["destination_country"]]
        + tx.get("intermediate_countries", [])
    )
    factors = []
    for country in locations:
        if country in HIGH_RISK_COUNTRIES:
            factors.append(f"HIGH_RISK_{country}")
        if country in TAX_HAVENS:
            factors.append(f"TAX_HAVEN_{country}")
    return {**path, "risk_factors": state.get("risk_factors", []) + factors}


def behavioral_analysis(state: AutolyticaState) -> dict:
    path = _path(state, "behavior_analysis")
    history = state["customer"].get("transaction_history", [])
    current = state["transaction"]
    alerts = []

    recent = [
        tx for tx in history
        if isinstance(tx.get("timestamp"), datetime.datetime)
        and (current["timestamp"] - tx["timestamp"]).days < 1
    ]
    recent.append(current)

    if len(recent) > 3 and all(tx["amount"] < 10000 for tx in recent):
        alerts.append("STRUCTURING_PATTERN")

    amounts = [tx["amount"] for tx in recent]
    if len(amounts) > 5 and statistics.stdev(amounts) < 500:
        alerts.append("UNIFORM_TRANSACTIONS")

    return {**path, "alerts": state.get("alerts", []) + alerts}


def crypto_risk_analysis(state: AutolyticaState) -> dict:
    path = _path(state, "crypto_analysis")
    if state["transaction"].get("asset_type") != "CRYPTO":
        return path

    details = state["transaction"].get("crypto_details", {})
    factors = []
    if details.get("mixer_used"):
        factors.append("CRYPTO_MIXER")
    if details.get("darknet_market") in DARKNET_MARKETS:
        factors.append("DARKNET_CONNECTION")
    if details.get("wallet_age_days", 0) < 7:
        factors.append("NEW_WALLET")

    return {**path, "risk_factors": state.get("risk_factors", []) + factors}


def sanctions_screening(state: AutolyticaState) -> dict:
    path = _path(state, "sanctions_check")
    hits = _check_sanctions(state["transaction"].get("parties", []))
    return {**path, "sanction_hits": hits}


def pep_screening(state: AutolyticaState) -> dict:
    path = _path(state, "pep_check")
    return {**path, "pep_status": _check_pep(state["customer"]["name"])}


def enhanced_due_diligence(state: AutolyticaState) -> dict:
    path = _path(state, "enhanced_dd")
    prompt = ChatPromptTemplate.from_messages([
        ("system", (
            "Conduct a deep AML investigation. "
            "At the end of your response, output a line starting with 'INDICATORS:' followed by "
            "a comma-separated list of compound snake-case risk codes only "
            "(e.g. INDICATORS: SHELL_COMPANY, LAYERING_DETECTED, PEP_LINKED). "
            "Use only compound codes with underscores — no single words."
        )),
        ("user", (
            "PEP status: {pep_status}\n"
            "Sanctions hits: {sanction_hits}\n"
            "Risk factors: {risk_factors}"
        )),
    ])
    response = (prompt | get_llm()).invoke({
        "pep_status": state.get("pep_status"),
        "sanction_hits": state.get("sanction_hits", []),
        "risk_factors": state.get("risk_factors", []),
    })
    # Extract only the structured INDICATORS line to avoid prose noise
    indicators: list[str] = []
    for line in response.content.splitlines():
        if line.strip().upper().startswith("INDICATORS:"):
            raw = line.split(":", 1)[1]
            indicators = [c.strip() for c in raw.split(",") if "_" in c and c.strip().isupper()]
            break
    return {
        **path,
        "risk_factors": state.get("risk_factors", []) + indicators,
        "llm_analysis": {
            **state.get("llm_analysis", {}),
            "edd_report": response.content,
        },
    }


def risk_scoring(state: AutolyticaState) -> dict:
    score = 0
    score += 40 * len(state.get("sanction_hits", []))
    score += 35 if state.get("pep_status") else 0
    score += 25 * len([r for r in state.get("risk_factors", []) if "CRYPTO" in r])
    score += 20 * len([r for r in state.get("risk_factors", []) if "HIGH_RISK" in r])
    score += 15 * len(state.get("llm_analysis", {}).get("document_risks", []))
    score += 10 * len(state.get("alerts", []))
    return {"risk_score": min(score, 100)}


def generate_sar(state: AutolyticaState) -> dict:
    path = _path(state, "sar_generation")
    return {
        **path,
        "reporting_status": "SAR_FILED",
        "case_id": state.get("case_id") or generate_case_id(),
        "sar_timestamp": datetime.datetime.now().isoformat(),
    }


def human_review(state: AutolyticaState) -> dict:
    path = _path(state, "human_review")
    return {
        **path,
        "reporting_status": "PENDING_REVIEW",
        "review_deadline": (
            datetime.datetime.now() + datetime.timedelta(hours=24)
        ).isoformat(),
    }


def persist_to_db(state: AutolyticaState) -> dict:
    """
    Write the completed AML screening result to SQLite.
    This is the bridge node that makes the case queryable via the SQL intelligence layer.
    """
    from sqlalchemy import text
    from autolytica.db.manager import DatabaseManager

    db = DatabaseManager()
    tx = state.get("transaction", {})
    customer = state.get("customer", {})

    sql = """
    INSERT OR REPLACE INTO aml_cases (
        case_id, transaction_id, amount, asset_type,
        origin_country, destination_country, intermediate_countries, parties,
        customer_name, customer_account_age_days,
        risk_score, decision_path, alerts, risk_factors,
        sanction_hits, pep_status, reporting_status, sar_filed, llm_analysis
    ) VALUES (
        :case_id, :transaction_id, :amount, :asset_type,
        :origin_country, :destination_country, :intermediate_countries, :parties,
        :customer_name, :customer_account_age_days,
        :risk_score, :decision_path, :alerts, :risk_factors,
        :sanction_hits, :pep_status, :reporting_status, :sar_filed, :llm_analysis
    )
    """
    params = {
        "case_id": state.get("case_id") or generate_case_id(),
        "transaction_id": tx.get("id", ""),
        "amount": tx.get("amount", 0),
        "asset_type": tx.get("asset_type", "FIAT"),
        "origin_country": tx.get("origin_country", ""),
        "destination_country": tx.get("destination_country", ""),
        "intermediate_countries": json.dumps(tx.get("intermediate_countries", [])),
        "parties": json.dumps(tx.get("parties", [])),
        "customer_name": customer.get("name", ""),
        "customer_account_age_days": customer.get("account_age_days", 0),
        "risk_score": state.get("risk_score", 0),
        "decision_path": json.dumps(state.get("decision_path", [])),
        "alerts": json.dumps(state.get("alerts", [])),
        "risk_factors": json.dumps(state.get("risk_factors", [])),
        "sanction_hits": json.dumps(state.get("sanction_hits", [])),
        "pep_status": 1 if state.get("pep_status") else 0,
        "reporting_status": state.get("reporting_status", ""),
        "sar_filed": 1 if state.get("reporting_status") == "SAR_FILED" else 0,
        "llm_analysis": json.dumps(state.get("llm_analysis", {})),
    }

    try:
        with db.engine.connect() as conn:
            result = conn.execute(text(sql), params)
            conn.commit()
            record_id = result.lastrowid
        db.close()
        logger.info(f"AML case persisted to DB: id={record_id}")
        return {"db_record_id": record_id}
    except Exception as e:
        logger.error(f"persist_to_db failed: {e}")
        db.close()
        return {"db_record_id": None}

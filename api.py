"""
Autolytica — FastAPI backend
REST API wrapping the three public graph functions for the Next.js frontend.
"""
import datetime
from typing import Any, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Autolytica API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, datetime.datetime):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(i) for i in obj]
    if hasattr(obj, "_mapping"):
        return {k: _serialize(v) for k, v in dict(obj._mapping).items()}
    return str(obj)


# ── Request models ─────────────────────────────────────────────────────────────

class ScreenRequest(BaseModel):
    amount: float
    asset_type: str
    origin_country: str
    destination_country: str
    parties: List[str] = []
    documents: List[str] = []
    mixer_used: bool = False
    wallet_age_days: int = 365
    customer_name: str
    account_age_days: int


class QueryRequest(BaseModel):
    question: str


class FullRequest(BaseModel):
    amount: float
    asset_type: str
    origin_country: str
    destination_country: str
    parties: List[str] = []
    documents: List[str] = []
    mixer_used: bool = False
    wallet_age_days: int = 365
    customer_name: str
    account_age_days: int
    question: Optional[str] = None


# ── Lifecycle ──────────────────────────────────────────────────────────────────

@app.on_event("startup")
def startup():
    from autolytica.db.schema import init_db
    from autolytica.sql.tools.vector_store import few_shot_retriever
    init_db()
    few_shot_retriever.seed_aml_examples()


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.post("/api/screen")
def screen(req: ScreenRequest):
    from autolytica.graph import screen_transaction

    transaction = {
        "id": f"TXN-{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')[:18]}",
        "amount": req.amount,
        "asset_type": req.asset_type,
        "origin_country": req.origin_country,
        "destination_country": req.destination_country,
        "parties": req.parties,
        "timestamp": datetime.datetime.now(),
        "documents": req.documents,
    }
    if req.asset_type == "CRYPTO":
        transaction["crypto_details"] = {
            "mixer_used": req.mixer_used,
            "wallet_age_days": req.wallet_age_days,
            "darknet_market": None,
        }

    customer = {
        "name": req.customer_name,
        "account_age_days": req.account_age_days,
        "transaction_history": [],
    }

    result = screen_transaction(transaction, customer)
    return _serialize({
        "risk_score": result.get("risk_score", 0),
        "reporting_status": result.get("reporting_status"),
        "case_id": result.get("case_id"),
        "db_record_id": result.get("db_record_id"),
        "decision_path": result.get("decision_path", []),
        "alerts": result.get("alerts", []),
        "risk_factors": result.get("risk_factors", []),
        "corroborating_evidence": result.get("corroborating_evidence") or [],
    })


@app.post("/api/query")
def query(req: QueryRequest):
    from autolytica.graph import query_cases

    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = query_cases(req.question.strip())

    rows = result.get("query_result")
    serialized_rows = []
    if rows and not isinstance(rows, str):
        try:
            serialized_rows = [dict(r._mapping) for r in rows]
        except Exception:
            serialized_rows = [{"result": str(r)} for r in rows]

    return _serialize({
        "sql_query": result.get("sql_query", ""),
        "plan": result.get("plan", ""),
        "results": serialized_rows,
        "execution_time_ms": result.get("execution_time_ms", 0),
        "cache_hit": result.get("cache_hit", False),
        "iterations": result.get("iterations", 0),
        "relevant_tables": result.get("relevant_tables") or [],
        "error": result.get("error"),
    })


@app.post("/api/full")
def full(req: FullRequest):
    from autolytica.graph import full_analysis

    transaction = {
        "id": f"TXN-{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')[:18]}",
        "amount": req.amount,
        "asset_type": req.asset_type,
        "origin_country": req.origin_country,
        "destination_country": req.destination_country,
        "parties": req.parties,
        "timestamp": datetime.datetime.now(),
        "documents": req.documents,
    }
    if req.asset_type == "CRYPTO":
        transaction["crypto_details"] = {
            "mixer_used": req.mixer_used,
            "wallet_age_days": req.wallet_age_days,
            "darknet_market": None,
        }

    customer = {
        "name": req.customer_name,
        "account_age_days": req.account_age_days,
        "transaction_history": [],
    }

    result = full_analysis(transaction, customer, req.question)

    rows = result.get("query_result")
    serialized_rows = []
    if rows and not isinstance(rows, str):
        try:
            serialized_rows = [dict(r._mapping) for r in rows]
        except Exception:
            serialized_rows = [{"result": str(r)} for r in rows]

    return _serialize({
        "risk_score": result.get("risk_score", 0),
        "reporting_status": result.get("reporting_status"),
        "case_id": result.get("case_id"),
        "db_record_id": result.get("db_record_id"),
        "decision_path": result.get("decision_path", []),
        "alerts": result.get("alerts", []),
        "risk_factors": result.get("risk_factors", []),
        "corroborating_evidence": result.get("corroborating_evidence") or [],
        "sql_query": result.get("sql_query"),
        "plan": result.get("plan"),
        "results": serialized_rows,
        "execution_time_ms": result.get("execution_time_ms", 0),
        "cache_hit": result.get("cache_hit", False),
        "iterations": result.get("iterations", 0),
    })


@app.get("/api/history")
def history():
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

    if err:
        raise HTTPException(status_code=500, detail=err)

    cases = [dict(r._mapping) for r in (rows or [])]
    total = len(cases)
    sar_count = sum(1 for c in cases if c.get("sar_filed") == 1)
    high_risk = sum(1 for c in cases if (c.get("risk_score") or 0) >= 65)
    avg_risk = round(sum(c.get("risk_score") or 0 for c in cases) / total, 1) if total else 0.0

    return _serialize({
        "cases": cases,
        "stats": {
            "total": total,
            "sar_count": sar_count,
            "high_risk": high_risk,
            "avg_risk": avg_risk,
        },
    })


if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)

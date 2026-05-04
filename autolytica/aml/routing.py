"""
Conditional routing functions for the AML pipeline nodes.
Imported by the main orchestration graph in autolytica/graph.py.
"""

from autolytica.config import settings
from autolytica.state import AutolyticaState


def route_initial_screening(state: AutolyticaState) -> str:
    tx = state["transaction"]
    if tx.get("asset_type") == "CRYPTO":
        return "CRYPTO_TRANSACTION"
    if tx["amount"] > 100_000:
        return "LARGE_TRANSACTION"
    if state["customer"]["account_age_days"] < 7:
        return "NEW_ACCOUNT"
    return "STANDARD_FLOW"


def route_crypto_analysis(state: AutolyticaState) -> str:
    if any("CRYPTO" in rf for rf in state.get("risk_factors", [])):
        return "HIGH_RISK_CRYPTO"
    return "NORMAL_CRYPTO"


def route_after_sanctions(state: AutolyticaState) -> str:
    return "SANCTION_HIT" if state.get("sanction_hits") else "NO_HIT"


def route_after_pep(state: AutolyticaState) -> str:
    if state.get("pep_status"):
        return "PEP_FOUND"
    # Also escalate to EDD for crypto risk indicators or newly-created accounts
    has_crypto_risk = any("CRYPTO" in rf for rf in state.get("risk_factors", []))
    is_new_account = (state.get("customer") or {}).get("account_age_days", 999) < 7
    if has_crypto_risk or is_new_account:
        return "PEP_FOUND"  # reuse EDD path
    return "NO_PEP"


def route_after_scoring(state: AutolyticaState) -> str:
    # Sanctions hits are mandatory SAR regardless of computed score
    if state.get("sanction_hits"):
        return "HIGH_RISK"
    return "HIGH_RISK" if state.get("risk_score", 0) >= settings.high_risk_score_threshold else "LOW_RISK"


def route_mode(state: AutolyticaState) -> str:
    """Top-level router: directs to AML pipeline or SQL pipeline based on mode."""
    mode = state.get("mode", "screen")
    if mode in ("screen", "full"):
        return "AML"
    return "SQL"


def route_after_persist(state: AutolyticaState) -> str:
    """After persisting, decide whether to enrich SAR or go directly to SQL / end."""
    mode = state.get("mode", "screen")
    score = state.get("risk_score", 0)

    if score >= 65:
        return "ENRICH_SAR"
    if mode == "full":
        return "SQL"
    return "END"


def route_after_sar(state: AutolyticaState) -> str:
    """After SAR generation/review, chain into SQL investigation if mode=full."""
    if state.get("mode") == "full" and state.get("question"):
        return "SQL"
    return "END"


def route_sql_cache(state: AutolyticaState) -> str:
    return "use_cache" if state.get("cache_hit") else "continue"


def route_sql_executor(state: AutolyticaState) -> str:
    from autolytica.config import settings as cfg

    if state.get("error") is None:
        return "cache_success"
    if state.get("iterations", 0) >= cfg.max_iterations:
        return "end"
    if not cfg.enable_self_correction:
        return "end"
    if not state.get("should_retry", True):
        return "end"
    return "reflect"

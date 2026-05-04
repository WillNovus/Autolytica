"""
Main Autolytica orchestration graph.

Topology (flat, unified state):

  ┌─────────────────────────────────────────────────────────────────┐
  │                        MODE ROUTER                              │
  │   mode="screen"/"full" → AML pipeline                          │
  │   mode="query"         → SQL DRGC pipeline                     │
  └──────┬──────────────────────────────────────────────────────────┘
         │
         ▼  AML PIPELINE
  initial_screening ──(route by tx type)──►  crypto_analysis
                                          ►  geo_analysis
                                          ►  edd              (new account)
                                          ►  document_check   (standard)
         │
  document_check ──► behavior_check ──► sanctions_check
                                               │
                                    ┌──────────┴──────────┐
                               SANCTION_HIT          NO_HIT
                               generate_sar       pep_check
                                                      │
                                           ┌──────────┴──────────┐
                                        PEP_FOUND            NO_PEP
                                           edd              score_risk
                                            │                    │
                                       score_risk        ┌───────┴───────┐
                                                     HIGH_RISK       LOW_RISK
                                                   generate_sar   human_review
         │
         ▼  BRIDGE
  persist_to_db ──(route after persist)──► sar_enricher  (risk >= 65)
                                         ► sql_init      (mode=full, low risk)
                                         ► END           (mode=screen, low risk)
         │
         ▼  SAR ENRICHER + FINALIZE
  sar_enricher ──► generate_sar / human_review ──(route after sar)──► sql_init / END

         │
         ▼  SQL DRGC PIPELINE
  sql_init ──► sql_check_cache ──(cache hit?)──► END
                                             ──► sql_planner
                                                      │
                                             sql_retrieve_few_shot
                                                      │
                                             sql_schema_linker
                                                      │
                                             sql_generator
                                                      │
                                             sql_executor ──(success)──► sql_cache_result ──► END
                                                      │
                                                   (error)
                                                      │
                                             sql_reflector ──► sql_executor  (loop, max 3)
"""

import time
from typing import Literal

from langgraph.graph import StateGraph, END
from loguru import logger

from autolytica.state import AutolyticaState

# ── AML nodes ─────────────────────────────────────────────────────────────────
from autolytica.aml.nodes import (
    initial_screening,
    document_analysis,
    geographic_risk_assessment,
    behavioral_analysis,
    crypto_risk_analysis,
    sanctions_screening,
    pep_screening,
    enhanced_due_diligence,
    risk_scoring,
    generate_sar,
    human_review,
    persist_to_db,
)
from autolytica.aml.routing import (
    route_mode,
    route_initial_screening,
    route_after_pep,
    route_after_scoring,
    route_after_persist,
    route_after_sar,
    route_sql_cache,
    route_sql_executor,
)

# ── SAR enricher ───────────────────────────────────────────────────────────────
from autolytica.sar.enricher import sar_enricher_node

# ── SQL DRGC nodes ────────────────────────────────────────────────────────────
from autolytica.sql.graph import (
    sql_init_node,
    sql_check_cache_node,
    sql_retrieve_few_shot_node,
    sql_cache_result_node,
)
from autolytica.sql.agents import (
    planner_node,
    schema_linker_node,
    generator_node,
    executor_node,
    reflector_node,
)


# ── Graph builder ─────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    g = StateGraph(AutolyticaState)

    # === AML NODES ============================================================
    g.add_node("initial_screening", initial_screening)
    g.add_node("crypto_analysis", crypto_risk_analysis)
    g.add_node("geo_analysis", geographic_risk_assessment)
    g.add_node("document_check", document_analysis)
    g.add_node("behavior_check", behavioral_analysis)
    g.add_node("sanctions_check", sanctions_screening)
    g.add_node("pep_check", pep_screening)
    g.add_node("edd", enhanced_due_diligence)
    g.add_node("score_risk", risk_scoring)
    g.add_node("generate_sar", generate_sar)
    g.add_node("human_review", human_review)
    g.add_node("persist_to_db", persist_to_db)

    # === SAR ENRICHER =========================================================
    g.add_node("sar_enricher", sar_enricher_node)

    # === SQL DRGC NODES =======================================================
    g.add_node("sql_init", sql_init_node)
    g.add_node("sql_check_cache", sql_check_cache_node)
    g.add_node("sql_planner", planner_node)
    g.add_node("sql_retrieve_few_shot", sql_retrieve_few_shot_node)
    g.add_node("sql_schema_linker", schema_linker_node)
    g.add_node("sql_generator", generator_node)
    g.add_node("sql_executor", executor_node)
    g.add_node("sql_reflector", reflector_node)
    g.add_node("sql_cache_result", sql_cache_result_node)

    # ── Entry: route by mode ──────────────────────────────────────────────────
    g.set_entry_point("initial_screening")

    # Wrap the entry with a mode-check for pure SQL mode
    # (LangGraph entry must be a single node; we handle mode in initial_screening routing)
    g.add_conditional_edges(
        "initial_screening",
        _route_entry,
        {
            "AML_CRYPTO": "crypto_analysis",
            "AML_LARGE": "geo_analysis",
            "AML_NEW_ACCOUNT": "geo_analysis",  # must still hit sanctions + PEP before EDD
            "AML_STANDARD": "document_check",
            "SQL": "sql_init",
        },
    )

    # ── AML internal edges ────────────────────────────────────────────────────
    # Both crypto paths join the main pipeline at geo_analysis so sanctions + PEP
    # are never skipped — escalation to EDD happens via route_after_pep instead.
    g.add_edge("crypto_analysis", "geo_analysis")
    g.add_edge("geo_analysis", "document_check")
    g.add_edge("document_check", "behavior_check")
    g.add_edge("behavior_check", "sanctions_check")

    # All paths go through pep_check; route_after_scoring guarantees SAR for sanction hits
    g.add_edge("sanctions_check", "pep_check")
    g.add_conditional_edges(
        "pep_check",
        route_after_pep,
        {"PEP_FOUND": "edd", "NO_PEP": "score_risk"},
    )
    g.add_edge("edd", "score_risk")

    g.add_conditional_edges(
        "score_risk",
        route_after_scoring,
        {"HIGH_RISK": "generate_sar", "LOW_RISK": "human_review"},
    )

    # ── Bridge: AML → DB → SAR enricher / SQL / end ───────────────────────────
    g.add_edge("generate_sar", "persist_to_db")
    g.add_edge("human_review", "persist_to_db")

    g.add_conditional_edges(
        "persist_to_db",
        route_after_persist,
        {
            "ENRICH_SAR": "sar_enricher",
            "SQL": "sql_init",
            "END": END,
        },
    )

    # sar_enricher feeds back to the SAR nodes that already ran — we use a
    # dedicated finalize node that re-runs generate_sar with enriched evidence
    g.add_edge("sar_enricher", "finalize_sar")
    g.add_node("finalize_sar", _finalize_sar)
    g.add_conditional_edges(
        "finalize_sar",
        route_after_sar,
        {"SQL": "sql_init", "END": END},
    )

    # ── SQL DRGC edges ────────────────────────────────────────────────────────
    g.add_edge("sql_init", "sql_check_cache")
    g.add_conditional_edges(
        "sql_check_cache",
        route_sql_cache,
        {"use_cache": END, "continue": "sql_planner"},
    )
    g.add_edge("sql_planner", "sql_retrieve_few_shot")
    g.add_edge("sql_retrieve_few_shot", "sql_schema_linker")
    g.add_edge("sql_schema_linker", "sql_generator")
    g.add_edge("sql_generator", "sql_executor")
    g.add_conditional_edges(
        "sql_executor",
        route_sql_executor,
        {
            "cache_success": "sql_cache_result",
            "reflect": "sql_reflector",
            "end": END,
        },
    )
    g.add_edge("sql_cache_result", END)
    g.add_edge("sql_reflector", "sql_executor")

    logger.info("Autolytica graph built")
    return g


# ── Helper nodes/functions ────────────────────────────────────────────────────

def _route_entry(state: AutolyticaState) -> str:
    """Combined mode + transaction-type router at graph entry."""
    mode = state.get("mode", "screen")
    if mode == "query":
        return "SQL"
    tx = state.get("transaction", {})
    if not tx:
        return "SQL"
    if tx.get("asset_type") == "CRYPTO":
        return "AML_CRYPTO"
    if tx.get("amount", 0) > 100_000:
        return "AML_LARGE"
    customer = state.get("customer", {})
    if customer.get("account_age_days", 999) < 7:
        return "AML_NEW_ACCOUNT"
    return "AML_STANDARD"


def _finalize_sar(state: AutolyticaState) -> dict:
    """
    Re-stamp the SAR with evidence summary from sar_enricher.
    The evidence blocks are already in state['corroborating_evidence'];
    this node formats a human-readable summary into llm_analysis.
    """
    evidence = state.get("corroborating_evidence") or []
    if not evidence:
        return {}

    summary_lines = []
    for block in evidence:
        summary_lines.append(f"[{block['label']}]")
        for row in block.get("rows", [])[:5]:
            summary_lines.append(f"  {row}")

    return {
        "llm_analysis": {
            **state.get("llm_analysis", {}),
            "sar_evidence_summary": "\n".join(summary_lines),
        }
    }


# ── Compiled graph singleton ──────────────────────────────────────────────────

def compile_graph():
    return build_graph().compile()


graph = compile_graph()


# ── Public run functions ──────────────────────────────────────────────────────

def _default_state(overrides: dict) -> AutolyticaState:
    base: AutolyticaState = {
        "mode": "screen",
        "transaction": None,
        "customer": None,
        "risk_score": 0,
        "alerts": [],
        "investigation": {},
        "llm_analysis": {},
        "risk_factors": [],
        "decision_path": [],
        "reporting_status": None,
        "documents": [],
        "pep_status": None,
        "sanction_hits": [],
        "case_id": None,
        "transaction_count": 0,
        "sar_timestamp": None,
        "review_deadline": None,
        "db_record_id": None,
        "corroborating_evidence": None,
        "question": None,
        "plan": None,
        "plan_steps": None,
        "relevant_tables": None,
        "schema_context": None,
        "schema_metadata": None,
        "sql_query": None,
        "sql_explanation": None,
        "few_shot_examples": None,
        "query_result": None,
        "result_preview": None,
        "execution_time_ms": None,
        "error": None,
        "error_type": None,
        "iterations": 0,
        "should_retry": True,
        "cache_hit": None,
        "messages": [],
        "start_time": None,
    }
    base.update(overrides)
    return base


def screen_transaction(transaction: dict, customer: dict) -> AutolyticaState:
    """Run AML screening on a single transaction."""
    state = _default_state({
        "mode": "screen",
        "transaction": transaction,
        "customer": customer,
        "documents": transaction.get("documents", []),
    })
    t0 = time.time()
    result = graph.invoke(state)
    logger.info(f"screen_transaction completed in {(time.time()-t0)*1000:.0f}ms")
    return result


def query_cases(question: str) -> AutolyticaState:
    """Answer a natural language question about the AML cases database."""
    state = _default_state({"mode": "query", "question": question})
    t0 = time.time()
    result = graph.invoke(state)
    logger.info(f"query_cases completed in {(time.time()-t0)*1000:.0f}ms")
    return result


def full_analysis(transaction: dict, customer: dict, question: str | None = None) -> AutolyticaState:
    """AML screen → persist → optional SQL investigation in one call."""
    state = _default_state({
        "mode": "full",
        "transaction": transaction,
        "customer": customer,
        "documents": transaction.get("documents", []),
        "question": question,
    })
    t0 = time.time()
    result = graph.invoke(state)
    logger.info(f"full_analysis completed in {(time.time()-t0)*1000:.0f}ms")
    return result

"""
DRGC SQL intelligence sub-graph.
Wired as a set of nodes/edges into the main Autolytica graph —
not compiled standalone; imported by autolytica/graph.py.
"""

import time

from autolytica.state import AutolyticaState
from autolytica.sql.tools.cache import semantic_cache
from autolytica.sql.tools.vector_store import few_shot_retriever
from autolytica.config import settings


# ── Node functions ────────────────────────────────────────────────────────────


def sql_init_node(state: AutolyticaState) -> dict:
    return {"start_time": time.time()}


def sql_check_cache_node(state: AutolyticaState) -> dict:
    question = state.get("question", "")
    if not question:
        return {"cache_hit": False}
    cached = semantic_cache.get(question)
    if cached:
        return {**cached, "cache_hit": True, "should_retry": False}
    return {"cache_hit": False}


def sql_retrieve_few_shot_node(state: AutolyticaState) -> dict:
    if not settings.enable_dynamic_few_shot:
        return {}
    examples = few_shot_retriever.retrieve(state.get("question", ""))
    return {"few_shot_examples": examples}


def sql_cache_result_node(state: AutolyticaState) -> dict:
    if state.get("error") is None and state.get("sql_query"):
        semantic_cache.set(
            state["question"],
            {
                "sql_query": state["sql_query"],
                "query_result": state.get("query_result"),
                "result_preview": state.get("result_preview"),
                "plan": state.get("plan"),
                "relevant_tables": state.get("relevant_tables"),
            },
        )
    return {}

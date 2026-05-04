from typing import TypedDict, Annotated, List, Optional, Dict, Any
from langchain_core.messages import BaseMessage
import operator


class AutolyticaState(TypedDict):
    """
    Unified state flowing through the Autolytica LangGraph.

    Three modes:
      "screen" — AML pipeline only (transaction input)
      "query"  — SQL DRGC pipeline only (natural language question)
      "full"   — AML pipeline → persist → SQL investigation
    """

    # === ROUTING ===
    mode: str  # "screen" | "query" | "full"

    # === AML PIPELINE ===
    transaction: Optional[dict]
    customer: Optional[dict]
    risk_score: int
    alerts: List[str]
    investigation: dict
    llm_analysis: dict
    risk_factors: List[str]
    decision_path: List[str]
    reporting_status: Optional[str]
    documents: List[str]
    pep_status: Optional[bool]
    sanction_hits: List[str]
    case_id: Optional[str]
    transaction_count: int
    sar_timestamp: Optional[str]
    review_deadline: Optional[str]

    # === PERSISTENCE BRIDGE ===
    # Written by persist_to_db; lets sar_enricher reference the stored record
    db_record_id: Optional[int]

    # === SAR EVIDENCE ===
    # SQL query results pulled by sar_enricher and injected into SAR generation
    corroborating_evidence: Optional[List[dict]]

    # === SQL INTELLIGENCE (DRGC) ===
    question: Optional[str]
    plan: Optional[str]
    plan_steps: Optional[List[str]]
    relevant_tables: Optional[List[str]]
    schema_context: Optional[str]
    schema_metadata: Optional[Dict[str, Any]]
    sql_query: Optional[str]
    sql_explanation: Optional[str]
    few_shot_examples: Optional[List[Dict[str, str]]]
    query_result: Optional[Any]
    result_preview: Optional[str]
    execution_time_ms: Optional[float]
    error: Optional[str]
    error_type: Optional[str]
    iterations: int
    should_retry: bool
    cache_hit: Optional[bool]

    # === METADATA ===
    messages: Annotated[List[BaseMessage], operator.add]
    start_time: Optional[float]

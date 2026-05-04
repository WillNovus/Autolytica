from langchain_core.prompts import ChatPromptTemplate
from loguru import logger

from autolytica.llm import get_llm
from autolytica.config import settings
from autolytica.state import AutolyticaState


_REFLECTION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a SQL debugging expert for AML investigation queries.\n\n"
        "Task:\n"
        "1. Analyze the error message carefully\n"
        "2. Review the schema to understand what went wrong\n"
        "3. Identify the specific issue (wrong column, syntax error, bad join, etc.)\n"
        "4. Return ONLY the corrected SQL — no markdown, no explanation\n\n"
        "SCHEMA:\n{schema_context}\n\n"
        "ORIGINAL QUESTION:\n{question}\n\n"
        "FAILED SQL:\n{sql_query}\n\n"
        "ERROR MESSAGE:\n{error}\n\n"
        "LOGICAL PLAN (reference):\n{plan}"
    )),
    ("user", "Fix the query:"),
])


def _classify_error(msg: str) -> str:
    m = msg.lower()
    if "column" in m and ("does not exist" in m or "not found" in m):
        return "column_not_found"
    if "table" in m and ("does not exist" in m or "not found" in m):
        return "table_not_found"
    if "syntax" in m:
        return "syntax_error"
    if "ambiguous" in m:
        return "ambiguous_column"
    if "timeout" in m:
        return "timeout"
    return "runtime_error"


def _format_preview(result, max_rows: int = 5) -> str:
    if isinstance(result, str):
        return result
    if not result:
        return "Query returned no results"
    try:
        if hasattr(result[0], "_mapping"):
            rows = [dict(r._mapping) for r in result[:max_rows]]
            preview = f"Returned {len(result)} row(s). Preview:\n"
            for i, row in enumerate(rows, 1):
                preview += f"  Row {i}: {row}\n"
            if len(result) > max_rows:
                preview += f"  ... ({len(result) - max_rows} more rows)"
            return preview
        return str(result[:max_rows])
    except Exception:
        return str(result)[:500]


class CriticAgent:
    """Executes SQL and drives the self-correction loop on failure."""

    def execute_and_validate(self, state: AutolyticaState) -> dict:
        from autolytica.db.manager import DatabaseManager

        logger.info("CRITIC: Executing SQL")
        sql = state.get("sql_query")
        if not sql:
            return {"error": "No SQL query to execute", "should_retry": False}

        db = DatabaseManager()
        result, error, elapsed = db.execute_query(sql)
        db.close()

        if error:
            logger.warning(f"Query failed: {error}")
            return {
                "error": error,
                "error_type": _classify_error(error),
                "query_result": None,
                "execution_time_ms": elapsed,
                "should_retry": True,
            }

        logger.info(f"Query succeeded in {elapsed:.1f}ms")
        return {
            "query_result": result,
            "result_preview": _format_preview(result),
            "execution_time_ms": elapsed,
            "error": None,
            "should_retry": False,
        }

    def reflect_and_fix(self, state: AutolyticaState) -> dict:
        iterations = state.get("iterations", 0)
        if iterations >= settings.max_iterations:
            logger.error(f"Max iterations ({settings.max_iterations}) reached")
            return {
                "should_retry": False,
                "error": f"Failed after {settings.max_iterations} attempts",
            }

        logger.info(f"CRITIC: Reflecting (attempt {iterations + 1})")
        try:
            response = (_REFLECTION_PROMPT | get_llm()).invoke({
                "question": state["question"],
                "plan": state.get("plan", ""),
                "schema_context": state.get("schema_context", ""),
                "sql_query": state.get("sql_query", ""),
                "error": state.get("error", ""),
            })
            from autolytica.sql.agents.generator import SQLGeneratorAgent
            fixed = SQLGeneratorAgent()._clean_sql(response.content)
            return {"sql_query": fixed, "iterations": iterations + 1, "should_retry": True}
        except Exception as e:
            logger.error(f"Reflection error: {e}")
            return {"error": f"Correction failed: {e}", "should_retry": False}


def executor_node(state: AutolyticaState) -> dict:
    return CriticAgent().execute_and_validate(state)


def reflector_node(state: AutolyticaState) -> dict:
    return CriticAgent().reflect_and_fix(state)

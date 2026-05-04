from typing import List
from langchain_core.prompts import ChatPromptTemplate
from loguru import logger

from autolytica.llm import get_fast_llm
from autolytica.state import AutolyticaState


class SchemaLinkerAgent:
    """
    Prunes irrelevant tables from the schema context.
    Uses the fast model — schema selection is lightweight.
    """

    _prompt = ChatPromptTemplate.from_messages([
        ("system", (
            "You are a database schema expert for AML investigations. "
            "Identify which tables are strictly necessary for the question.\n\n"
            "Rules:\n"
            "- Include a table ONLY if clearly needed\n"
            "- Return ONLY a comma-separated list of table names (no explanations)\n\n"
            "Example:\n"
            "Question: 'Total risk score by country'\n"
            "Available Tables: aml_cases, customers, products\n"
            "Response: aml_cases"
        )),
        ("user", (
            "Question: {question}\n\n"
            "Plan: {plan}\n\n"
            "Available Tables: {all_tables}\n\n"
            "Return comma-separated table names:"
        )),
    ])

    def _select_tables(self, question: str, plan: str, all_tables: List[str]) -> List[str]:
        try:
            response = (self._prompt | get_fast_llm()).invoke({
                "question": question,
                "plan": plan,
                "all_tables": ", ".join(all_tables),
            })
            selected = [t.strip() for t in response.content.split(",")]
            valid = [t for t in selected if t in all_tables]
            logger.info(f"Schema linker selected {len(valid)}/{len(all_tables)} tables")
            return valid or all_tables[:5]
        except Exception as e:
            logger.error(f"Table selection error: {e}")
            return all_tables[:5]

    def retrieve_schema(self, state: AutolyticaState) -> dict:
        from autolytica.db.manager import DatabaseManager

        logger.info("SCHEMA LINKER: Retrieving relevant schema")
        db = DatabaseManager()
        question = state["question"]
        plan = state.get("plan", "")

        try:
            all_tables = db.get_all_table_names()
            selected = self._select_tables(question, plan, all_tables) if plan else all_tables[:10]
            schema_context = db.get_schema_for_tables(selected)
            schema_metadata = {t: db.get_table_metadata(t) for t in selected}
            db.close()
            return {
                "relevant_tables": selected,
                "schema_context": schema_context,
                "schema_metadata": schema_metadata,
            }
        except Exception as e:
            db.close()
            logger.error(f"Schema retrieval failed: {e}")
            return {"error": f"Schema retrieval failed: {e}", "should_retry": False}


def schema_linker_node(state: AutolyticaState) -> dict:
    return SchemaLinkerAgent().retrieve_schema(state)

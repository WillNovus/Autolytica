import re
from langchain_core.prompts import ChatPromptTemplate, FewShotChatMessagePromptTemplate
from loguru import logger

from autolytica.llm import get_llm
from autolytica.config import settings
from autolytica.state import AutolyticaState


_SYSTEM = """You are an expert SQL engineer working on AML (Anti-Money Laundering) investigations.

CRITICAL RULES:
1. Use ONLY the provided schema — never hallucinate table or column names
2. Follow the logical plan exactly
3. Think before coding — briefly explain your approach first (Chain-of-Thought)
4. Return the final SQL after your explanation

SCHEMA:
{schema_context}

LOGICAL PLAN:
{plan}

USER QUESTION:
{question}

Think through the solution, then write the SQL:"""


class SQLGeneratorAgent:
    """Translates logical plans into SQL using Chain-of-Thought reasoning."""

    _prompt = ChatPromptTemplate.from_messages([
        ("system", _SYSTEM),
        ("user", "Generate the SQL query:"),
    ])

    _example_prompt = ChatPromptTemplate.from_messages([
        ("human", "{question}"),
        ("ai", "{sql}"),
    ])

    def _clean_sql(self, raw: str) -> str:
        sql = raw.replace("```sql", "").replace("```", "").strip()
        lines = sql.split("\n")
        for i, line in enumerate(lines):
            if any(kw in line.upper() for kw in ["SELECT", "WITH", "INSERT", "UPDATE", "DELETE"]):
                return "\n".join(lines[i:]).strip()
        return sql

    def generate(self, state: AutolyticaState) -> dict:
        logger.info("GENERATOR: Creating SQL from plan")
        schema_context = state.get("schema_context", "")
        if not schema_context:
            return {"error": "Cannot generate SQL without schema context", "should_retry": False}

        few_shot = state.get("few_shot_examples")
        try:
            if few_shot and settings.enable_dynamic_few_shot:
                few_shot_prompt = FewShotChatMessagePromptTemplate(
                    example_prompt=self._example_prompt,
                    examples=[{"question": e["question"], "sql": e["sql"]} for e in few_shot],
                )
                prompt = ChatPromptTemplate.from_messages([
                    ("system", _SYSTEM),
                    few_shot_prompt,
                    ("user", "Generate the SQL query:"),
                ])
            else:
                prompt = self._prompt

            response = (prompt | get_llm()).invoke({
                "question": state["question"],
                "plan": state.get("plan", ""),
                "schema_context": schema_context,
            })
            sql = self._clean_sql(response.content)
            logger.info(f"SQL generated ({len(sql)} chars)")
            return {"sql_query": sql, "sql_explanation": response.content}

        except Exception as e:
            logger.error(f"Generator error: {e}")
            return {"error": f"SQL generation failed: {e}", "should_retry": False}


def generator_node(state: AutolyticaState) -> dict:
    return SQLGeneratorAgent().generate(state)

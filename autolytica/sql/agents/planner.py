import re
from langchain_core.prompts import ChatPromptTemplate
from loguru import logger

from autolytica.llm import get_llm
from autolytica.state import AutolyticaState


class PlannerAgent:
    """Decomposes a natural language question into a structured logical plan."""

    _prompt = ChatPromptTemplate.from_messages([
        ("system", (
            "You are a data architect specialising in SQL query planning for AML investigations.\n\n"
            "Your task: decompose the user's question into clear logical steps.\n\n"
            "Guidelines:\n"
            "1. Identify the core intent (aggregation, filtering, trend, join)\n"
            "2. Break it into atomic logical steps\n"
            "3. Specify filters, groupings, and orderings needed\n"
            "4. Do NOT write any SQL — plans only\n\n"
            "Output a numbered list."
        )),
        ("user", "{question}"),
    ])

    def plan(self, state: AutolyticaState) -> dict:
        logger.info("PLANNER: Decomposing question")
        try:
            response = (self._prompt | get_llm()).invoke({"question": state["question"]})
            plan = response.content
            steps = re.findall(r"^\d+\..*$", plan, re.MULTILINE)
            logger.info(f"Plan generated: {len(steps)} steps")
            return {"plan": plan, "plan_steps": steps, "iterations": 0, "should_retry": True}
        except Exception as e:
            logger.error(f"Planner error: {e}")
            return {"error": f"Planning failed: {e}", "should_retry": False}


def planner_node(state: AutolyticaState) -> dict:
    return PlannerAgent().plan(state)

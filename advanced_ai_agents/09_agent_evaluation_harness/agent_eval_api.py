from pathlib import Path

from agent_eval import load_cases, run_cases
from fastapi import APIRouter, Depends
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.graph import build_react_graph
from agentforge.tools.math_tools import calculator

router = APIRouter(prefix="/agent-eval", tags=["agent-evaluation"])
CASES = Path(__file__).with_name("cases.jsonl")


@tool
def word_count(text: str) -> str:
    """Count the words in a piece of text."""
    return str(len(text.split()))


@router.post("/run")
def run(llm: BaseChatModel = Depends(get_llm)) -> dict:
    graph = build_react_graph(llm, [calculator, word_count], "Use tools for arithmetic and counting.")
    cases = load_cases(CASES)
    report = run_cases(lambda q: graph.invoke({"messages": [HumanMessage(content=q)]})["messages"], cases)
    return {
        "summary": report.summary(cases),
        "results": [
            {
                "id": r.case_id,
                "passed": r.passed,
                "error": r.error,
                "failed_checks": [c.name for c in r.checks if not c.passed],
            }
            for r in report.results
        ],
    }


app = create_app("Agent Evaluation Harness", [router])

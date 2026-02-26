import operator
from typing import Annotated, Any, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

WRITE = """[write] Write the following. Be concrete and keep it under {words} words.

Task: {task}"""

CRITIQUE = """[critique] You are a strict editor. Score the draft from 1 to 10 against the task and list specific problems.
Reply as json: {{"score": 7, "issues": ["problem one", "problem two"]}}

Task: {task}

Draft:
{draft}"""

REVISE = """[revise] Rewrite the draft so it fixes every issue below. Keep what already works.

Task: {task}

Issues:
{issues}

Current draft:
{draft}"""


class Critique(BaseModel):
    score: int = Field(ge=1, le=10)
    issues: list[str] = Field(default_factory=list)


class State(TypedDict, total=False):
    task: str
    draft: str
    critique: Critique
    rounds: int
    history: Annotated[list[dict[str, Any]], operator.add]


class ReflectionAgent:
    """write, critique, revise. stops when the editor is happy or the round budget is spent"""

    def __init__(
        self,
        writer: BaseChatModel,
        critic: BaseChatModel | None = None,
        threshold: int = 8,
        max_rounds: int = 3,
        words: int = 150,
    ):
        self.writer = writer
        self.critic = critic or writer  # a second, stronger model as critic usually helps
        self.threshold = threshold
        self.max_rounds = max_rounds
        self.words = words
        self.graph = self._build()

    def write(self, state: State) -> State:
        if state.get("draft"):
            issues = "\n".join(f"- {i}" for i in state["critique"].issues)
            prompt = REVISE.format(task=state["task"], issues=issues, draft=state["draft"])
        else:
            prompt = WRITE.format(task=state["task"], words=self.words)
        return {"draft": str(self.writer.invoke(prompt).content).strip(), "rounds": state.get("rounds", 0) + 1}

    def critique(self, state: State) -> State:
        prompt = CRITIQUE.format(task=state["task"], draft=state["draft"])
        crit = self.critic.with_structured_output(Critique).invoke(prompt)
        return {"critique": crit, "history": [{"round": state["rounds"], "score": crit.score, "issues": crit.issues}]}

    def decide(self, state: State) -> str:
        if state["critique"].score >= self.threshold or state["rounds"] >= self.max_rounds:
            return END
        return "write"

    def _build(self):
        g = StateGraph(State)
        g.add_node("write", self.write)
        g.add_node("critique", self.critique)
        g.add_edge(START, "write")
        g.add_edge("write", "critique")
        g.add_conditional_edges("critique", self.decide, {"write": "write", END: END})
        return g.compile()

    def run(self, task: str) -> dict[str, Any]:
        out = self.graph.invoke({"task": task, "history": []})
        return {
            "draft": out["draft"],
            "final_score": out["critique"].score,
            "rounds": out["rounds"],
            "history": out["history"],
            "accepted": out["critique"].score >= self.threshold,
        }

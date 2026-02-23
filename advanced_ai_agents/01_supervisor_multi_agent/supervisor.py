import operator
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel

from agentforge.graph import build_react_graph
from agentforge.tools.math_tools import calculator

SUPERVISOR = """[supervisor] You coordinate a team. Decide who should act next, or FINISH when the user's request is fully answered.

Team:
{team}

Rules: never call the same worker twice in a row without a reason, and choose FINISH as soon as the answer is complete.
Reply as json: {{"next": "<worker name or FINISH>", "reason": "<short reason>"}}

Conversation so far:
{transcript}"""


class Route(BaseModel):
    next: str
    reason: str = ""


class State(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    next: str
    steps: int
    log: Annotated[list[str], operator.add]


@dataclass
class Worker:
    name: str
    role: str
    prompt: str
    tools: list[BaseTool] = field(default_factory=list)


DEFAULT_TEAM = [
    Worker("researcher", "finds facts and background", "You are a researcher. Give concise, factual notes.", []),
    Worker(
        "analyst",
        "does calculations and checks numbers",
        "You are an analyst. Use the calculator for every calculation.",
        [calculator],
    ),
    Worker(
        "writer",
        "writes the final answer for the user",
        "You are a writer. Produce the final answer in clear prose using the notes so far.",
        [],
    ),
]


def transcript(messages: list[AnyMessage], limit: int = 12) -> str:
    return "\n".join(f"{getattr(m, 'name', None) or m.type}: {m.content}" for m in messages[-limit:])


class SupervisorTeam:
    def __init__(self, llm: BaseChatModel, team: list[Worker] | None = None, max_steps: int = 6):
        self.llm = llm
        self.team = {w.name: w for w in (team or DEFAULT_TEAM)}
        self.max_steps = max_steps
        self.graph = self._build()

    def supervisor(self, state: State) -> dict[str, Any]:
        steps = state.get("steps", 0)
        if steps >= self.max_steps:
            return {"next": "FINISH", "log": [f"step limit {self.max_steps} reached"]}
        team_text = "\n".join(f"- {w.name}: {w.role}" for w in self.team.values())
        prompt = SUPERVISOR.format(team=team_text, transcript=transcript(state["messages"]))
        route = self.llm.with_structured_output(Route).invoke(prompt)
        choice = route.next if route.next in self.team else "FINISH"  # unknown names end the run instead of crashing
        return {"next": choice, "steps": steps + 1, "log": [f"{choice}: {route.reason}"]}

    def _worker_node(self, worker: Worker) -> Callable[[State], dict[str, Any]]:
        agent = build_react_graph(self.llm, worker.tools, worker.prompt)

        def run(state: State) -> dict[str, Any]:
            result = agent.invoke({"messages": state["messages"]}, {"recursion_limit": 10})
            text = str(result["messages"][-1].content)
            return {"messages": [AIMessage(content=text, name=worker.name)]}

        return run

    def route_from_supervisor(self, state: State) -> Literal["__end__"] | str:
        return END if state["next"] == "FINISH" else state["next"]

    def _build(self):
        g = StateGraph(State)
        g.add_node("supervisor", self.supervisor)
        for name, worker in self.team.items():
            g.add_node(name, self._worker_node(worker))
            g.add_edge(name, "supervisor")
        g.add_edge(START, "supervisor")
        g.add_conditional_edges("supervisor", self.route_from_supervisor)
        return g.compile()

    def run(self, request: str) -> dict[str, Any]:
        out = self.graph.invoke({"messages": [HumanMessage(content=request)], "steps": 0, "log": []})
        final = next((m for m in reversed(out["messages"]) if isinstance(m, AIMessage)), None)
        return {"answer": str(final.content) if final else "", "log": out["log"], "steps": out["steps"]}

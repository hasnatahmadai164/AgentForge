import operator
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from agentforge.graph import build_react_graph, run_react
from agentforge.tools.math_tools import calculator, current_time

PLANNER = """[planner] Break the objective into 2 to 6 concrete steps that can each be done with the available tools.
Tools: {tools}
Reply as json: {{"steps": ["step one", "step two"]}}

Objective: {objective}"""

REPLANNER = """[replanner] Objective: {objective}

Steps done so far:
{done}

Remaining plan:
{remaining}

Decide what to do next. Reply as json:
{{"action": "continue" | "replan" | "finish", "answer": "final answer when finishing, otherwise empty", "new_steps": ["only when replanning"]}}"""


class Plan(BaseModel):
    steps: list[str] = Field(min_length=1, max_length=8)


class Decision(BaseModel):
    action: Literal["continue", "replan", "finish"]
    answer: str = ""
    new_steps: list[str] = Field(default_factory=list)


class State(TypedDict, total=False):
    objective: str
    plan: list[str]
    past_steps: Annotated[list[tuple[str, str]], operator.add]
    answer: str
    iterations: int


class PlanExecuteAgent:
    """plan first, execute step by step, and look at the plan again after every step"""

    def __init__(self, llm: BaseChatModel, tools: list[BaseTool] | None = None, max_iterations: int = 8):
        self.llm = llm
        self.tools = tools or [calculator, current_time]
        self.max_iterations = max_iterations
        self.executor = build_react_graph(
            llm, self.tools, "You complete exactly one step of a larger plan. Be brief and report the result."
        )
        self.graph = self._build()

    def planner(self, state: State) -> State:
        prompt = PLANNER.format(tools=", ".join(t.name for t in self.tools), objective=state["objective"])
        return {"plan": self.llm.with_structured_output(Plan).invoke(prompt).steps, "iterations": 0}

    def execute(self, state: State) -> State:
        step = state["plan"][0]
        context = "\n".join(f"{s} -> {r}" for s, r in state.get("past_steps", []))
        result = run_react(
            self.executor, f"Objective: {state['objective']}\nDone so far:\n{context or 'nothing'}\nYour step: {step}"
        )
        return {"past_steps": [(step, result)], "iterations": state.get("iterations", 0) + 1}

    def replan(self, state: State) -> State:
        remaining = state["plan"][1:]
        if state["iterations"] >= self.max_iterations:
            done = state["past_steps"][-1][1] if state.get("past_steps") else ""
            return {"answer": f"Stopped after {self.max_iterations} steps. Last result: {done}"}
        prompt = REPLANNER.format(
            objective=state["objective"],
            done="\n".join(f"- {s}: {r}" for s, r in state["past_steps"]),
            remaining="\n".join(f"- {s}" for s in remaining) or "(none)",
        )
        decision = self.llm.with_structured_output(Decision).invoke(prompt)
        if decision.action == "finish" or (decision.action == "continue" and not remaining):
            return {"answer": decision.answer or state["past_steps"][-1][1]}
        if decision.action == "replan" and decision.new_steps:
            return {"plan": decision.new_steps}
        return {"plan": remaining}

    def should_continue(self, state: State) -> str:
        return END if state.get("answer") else "execute"

    def _build(self):
        g = StateGraph(State)
        g.add_node("planner", self.planner)
        g.add_node("execute", self.execute)
        g.add_node("replan", self.replan)
        g.add_edge(START, "planner")
        g.add_edge("planner", "execute")
        g.add_edge("execute", "replan")
        g.add_conditional_edges("replan", self.should_continue, {"execute": "execute", END: END})
        return g.compile()

    def run(self, objective: str) -> dict[str, Any]:
        out = self.graph.invoke(
            {"objective": objective, "past_steps": []}, {"recursion_limit": self.max_iterations * 3 + 5}
        )
        return {"answer": out["answer"], "steps": [{"step": s, "result": r} for s, r in out["past_steps"]]}

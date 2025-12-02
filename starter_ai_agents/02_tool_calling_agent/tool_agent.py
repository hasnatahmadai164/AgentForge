from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError

from agentforge.graph import build_react_graph
from agentforge.tools.math_tools import calculator, current_time

SYSTEM = (
    "You are a careful assistant with tools. Use the calculator for any arithmetic and "
    "unit_convert for conversions. Never do math in your head."
)

_factors = {("km", "mi"): 0.621371, ("mi", "km"): 1.609344, ("kg", "lb"): 2.204623, ("lb", "kg"): 0.453592}


@tool
def unit_convert(value: float, from_unit: str, to_unit: str) -> str:
    """Convert between km/mi, kg/lb and c/f."""
    a, b = from_unit.lower(), to_unit.lower()
    if (a, b) == ("c", "f"):
        return f"{value * 9 / 5 + 32:.2f}"
    if (a, b) == ("f", "c"):
        return f"{(value - 32) * 5 / 9:.2f}"
    factor = _factors.get((a, b))
    if factor is None:
        return f"error: cannot convert {from_unit} to {to_unit}"
    return f"{value * factor:.2f}"


@tool
def word_count(text: str) -> str:
    """Count the words in a piece of text."""
    return str(len(text.split()))


DEFAULT_TOOLS: list[BaseTool] = [calculator, current_time, unit_convert, word_count]


@dataclass
class ToolStep:
    tool: str
    args: dict
    result: str


@dataclass
class AgentRun:
    answer: str
    steps: list[ToolStep] = field(default_factory=list)


class ToolAgent:
    def __init__(self, llm: BaseChatModel, tools: list[BaseTool] | None = None, max_steps: int = 6):
        self.max_steps = max_steps
        self.graph = build_react_graph(llm, tools or DEFAULT_TOOLS, SYSTEM, checkpointer=InMemorySaver())

    def ask(self, question: str, thread_id: str = "default") -> AgentRun:
        config = {"recursion_limit": self.max_steps * 2 + 1, "configurable": {"thread_id": thread_id}}
        try:
            result = self.graph.invoke({"messages": [HumanMessage(content=question)]}, config)
        except GraphRecursionError:
            return AgentRun(answer=f"I stopped after {self.max_steps} tool steps without a final answer.")
        return AgentRun(answer=str(result["messages"][-1].content), steps=self._steps(result["messages"]))

    @staticmethod
    def _steps(messages: list) -> list[ToolStep]:
        # only look at this turn, the thread keeps older turns too
        start = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        turn = messages[start:]
        results = {m.tool_call_id: str(m.content) for m in turn if isinstance(m, ToolMessage)}
        steps = []
        for m in turn:
            if isinstance(m, AIMessage):
                for call in m.tool_calls:
                    steps.append(ToolStep(call["name"], call["args"], results.get(call["id"], "")))
        return steps

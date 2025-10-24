"""A scratchpad the model can think in. It does no work itself, it gives structure to multi step reasoning."""

from dataclasses import dataclass, field
from typing import Literal

from langchain_core.tools import BaseTool, tool

Next = Literal["continue", "validate", "final_answer"]


@dataclass
class Notebook:
    max_steps: int = 20
    steps: list[dict[str, str]] = field(default_factory=list)

    def add(self, kind: str, title: str, text: str, extra: str = "") -> str:
        if len(self.steps) >= self.max_steps:
            return "You have used all reasoning steps. Give your final answer now."
        self.steps.append({"kind": kind, "title": title, "text": text, "extra": extra})
        left = self.max_steps - len(self.steps)
        return f"step {len(self.steps)} noted ({left} left)"


def reasoning_tools(notebook: Notebook | None = None) -> list[BaseTool]:
    book = notebook if notebook is not None else Notebook()

    @tool
    def think(title: str, thought: str, confidence: float = 0.5) -> str:
        """Write down a thought before acting. Use it to plan, break a problem apart or weigh options."""
        return book.add("think", title, thought, f"confidence {max(0.0, min(confidence, 1.0)):.2f}")

    @tool
    def analyze(title: str, result: str, analysis: str, next_action: Next = "continue") -> str:
        """Look at the result of an action and decide what to do next: continue, validate or final_answer."""
        return book.add("analyze", title, f"{result}\n{analysis}", next_action)

    return [think, analyze]

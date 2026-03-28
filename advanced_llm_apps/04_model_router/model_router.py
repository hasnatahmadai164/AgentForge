"""Send easy prompts to a cheap model and hard ones to a strong model, and fall back
to the next model in the chain when a call fails. Tracks spend against a budget."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage

from agentforge.errors import AgentForgeError
from agentforge.tokens import count_tokens


class BudgetExceeded(AgentForgeError):
    pass


class AllModelsFailed(AgentForgeError):
    pass


@dataclass
class ModelSpec:
    name: str
    llm: BaseChatModel
    tier: int  # 0 is cheapest
    input_per_million: float = 0.0
    output_per_million: float = 0.0

    def cost(self, in_tokens: int, out_tokens: int) -> float:
        return (in_tokens * self.input_per_million + out_tokens * self.output_per_million) / 1_000_000


HARD_WORDS = re.compile(
    r"\b(prove|derive|analy[sz]e|architecture|trade-?offs?|optimi[sz]e|refactor|debug|step by step|compare)\b",
    re.I,
)
CODE_HINT = re.compile(r"```|def \w+\(|class \w+|select .+ from", re.I)


def score_complexity(prompt: str) -> float:
    """cheap heuristic in the range 0 to 1, no model call needed"""
    score = min(count_tokens(prompt) / 400, 0.4)
    score += 0.25 * min(len(HARD_WORDS.findall(prompt)), 2)
    if CODE_HINT.search(prompt):
        score += 0.2
    if prompt.count("?") > 2:
        score += 0.1
    return round(min(score, 1.0), 3)


@dataclass
class RouteResult:
    answer: str
    model: str
    tier: int
    complexity: float
    cost: float
    attempts: list[str] = field(default_factory=list)


@dataclass
class ModelRouter:
    models: list[ModelSpec]
    hard_threshold: float = 0.45
    budget: float | None = None
    spent: float = 0.0
    scorer: Callable[[str], float] = score_complexity

    def __post_init__(self) -> None:
        if not self.models:
            raise ValueError("give the router at least one model")
        self.models = sorted(self.models, key=lambda m: m.tier)

    def pick_order(self, complexity: float) -> list[ModelSpec]:
        hard = complexity >= self.hard_threshold
        first = self.models[-1] if hard else self.models[0]
        # the preferred model goes first, the rest follow from nearest tier outwards
        rest = sorted((m for m in self.models if m is not first), key=lambda m: abs(m.tier - first.tier))
        return [first, *rest]

    def route(self, prompt: str, force_model: str | None = None) -> RouteResult:
        if self.budget is not None and self.spent >= self.budget:
            raise BudgetExceeded(f"budget of {self.budget} is used up")
        complexity = self.scorer(prompt)
        order = self.pick_order(complexity)
        if force_model:
            chosen = [m for m in self.models if m.name == force_model]
            if not chosen:
                raise ValueError(f"unknown model {force_model}")
            order = chosen
        attempts: list[str] = []
        for spec in order:
            try:
                reply = spec.llm.invoke([HumanMessage(content=prompt)])
            except Exception as exc:
                attempts.append(f"{spec.name}: {exc.__class__.__name__}")
                continue
            answer = str(reply.content)
            cost = spec.cost(count_tokens(prompt), count_tokens(answer))
            self.spent += cost
            attempts.append(f"{spec.name}: ok")
            return RouteResult(answer, spec.name, spec.tier, complexity, cost, attempts)
        raise AllModelsFailed("; ".join(attempts))

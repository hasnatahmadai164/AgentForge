import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel, Field


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]


@dataclass
class Trajectory:
    answer: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    model_calls: int = 0

    @property
    def tools_used(self) -> list[str]:
        return [c.name for c in self.tool_calls]


def trajectory_from_messages(messages: list[BaseMessage]) -> Trajectory:
    calls: list[ToolCall] = []
    model_calls = 0
    answer = ""
    for m in messages:
        if isinstance(m, AIMessage):
            model_calls += 1
            calls += [ToolCall(c["name"], c["args"]) for c in m.tool_calls]
            if not m.tool_calls:
                answer = str(m.content)
    return Trajectory(answer, calls, model_calls)


class TrajectoryCase(BaseModel):
    id: str
    question: str
    expected_tools: list[str] = Field(
        default_factory=list
    )  # must appear in this order, other calls may sit between them
    forbidden_tools: list[str] = Field(default_factory=list)
    answer_contains: list[str] = Field(default_factory=list)
    max_model_calls: int = 6


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def is_subsequence(wanted: list[str], actual: list[str]) -> bool:
    it = iter(actual)
    return all(any(name == step for step in it) for name in wanted)


def check_case(case: TrajectoryCase, traj: Trajectory) -> list[Check]:
    used = traj.tools_used
    checks = [
        Check("expected_tools", is_subsequence(case.expected_tools, used), f"wanted {case.expected_tools}, got {used}"),
        Check(
            "forbidden_tools",
            not set(case.forbidden_tools) & set(used),
            f"used {sorted(set(case.forbidden_tools) & set(used))}",
        ),
        Check(
            "answer_contains",
            all(s.lower() in traj.answer.lower() for s in case.answer_contains),
            f"answer was {traj.answer[:80]!r}",
        ),
        Check(
            "efficiency",
            traj.model_calls <= case.max_model_calls,
            f"{traj.model_calls} model calls, budget {case.max_model_calls}",
        ),
    ]
    return checks


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    checks: list[Check]
    trajectory: Trajectory | None = None
    error: str = ""


@dataclass
class Report:
    results: list[CaseResult]

    @property
    def pass_rate(self) -> float:
        return sum(r.passed for r in self.results) / len(self.results) if self.results else 0.0

    def summary(self, cases: list[TrajectoryCase]) -> dict[str, Any]:
        by_id = {c.id: c for c in cases}
        wanted = hit = called = 0
        model_calls = []
        for r in self.results:
            if not r.trajectory:
                continue
            expected = by_id[r.case_id].expected_tools
            wanted += len(expected)
            hit += sum(1 for t in expected if t in r.trajectory.tools_used)
            called += len(r.trajectory.tools_used)
            model_calls.append(r.trajectory.model_calls)
        return {
            "cases": len(self.results),
            "pass_rate": round(self.pass_rate, 3),
            "tool_recall": round(hit / wanted, 3) if wanted else 1.0,
            "tool_calls_per_case": round(called / max(len(self.results), 1), 2),
            "avg_model_calls": round(sum(model_calls) / len(model_calls), 2) if model_calls else 0.0,
            "failed": [r.case_id for r in self.results if not r.passed],
        }


def load_cases(path: str | Path) -> list[TrajectoryCase]:
    rows = (json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip())
    return [TrajectoryCase(**row) for row in rows]


def run_cases(run_agent: Callable[[str], list[BaseMessage]], cases: list[TrajectoryCase]) -> Report:
    results = []
    for case in cases:
        try:
            traj = trajectory_from_messages(run_agent(case.question))
        except Exception as exc:  # a crashing agent is a failed case, not a crashed eval
            results.append(CaseResult(case.id, False, [], error=f"{type(exc).__name__}: {exc}"))
            continue
        checks = check_case(case, traj)
        results.append(CaseResult(case.id, all(c.passed for c in checks), checks, traj))
    return Report(results)

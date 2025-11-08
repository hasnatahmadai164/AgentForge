import statistics
from collections.abc import Callable
from dataclasses import dataclass, field

from agentforge.evaluation.dataset import EvalCase

Metric = Callable[[EvalCase, str], float]


@dataclass
class CaseResult:
    case_id: str
    answer: str
    scores: dict[str, float]
    error: str | None = None


@dataclass
class Report:
    results: list[CaseResult] = field(default_factory=list)

    def mean(self, metric: str) -> float:
        values = [r.scores[metric] for r in self.results if metric in r.scores]
        return statistics.fmean(values) if values else 0.0

    @property
    def failures(self) -> list[CaseResult]:
        return [r for r in self.results if r.error]

    def summary(self) -> dict[str, float]:
        names = sorted({m for r in self.results for m in r.scores})
        out = {name: round(self.mean(name), 4) for name in names}
        out["cases"] = float(len(self.results))
        out["errors"] = float(len(self.failures))
        return out


def evaluate(cases: list[EvalCase], system: Callable[[str], str], metrics: dict[str, Metric]) -> Report:
    report = Report()
    for case in cases:
        try:
            answer = system(case.question)
        except Exception as exc:  # one bad case should not stop the run
            report.results.append(CaseResult(case.id, "", {}, error=f"{type(exc).__name__}: {exc}"))
            continue
        scores = {name: fn(case, answer) for name, fn in metrics.items()}
        report.results.append(CaseResult(case.id, answer, scores))
    return report

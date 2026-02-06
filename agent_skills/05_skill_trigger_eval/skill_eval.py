import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "01_skill_loader"))
from skill_loader import SkillRegistry

CHOOSE = """Pick the single best skill for the request, or none if no skill fits.
Reply with the skill name only, or the word none.

Skills:
{catalog}

Request: {prompt}"""


@dataclass
class TriggerCase:
    prompt: str
    expected: str | None  # None means no skill should fire


def load_cases(path: str | Path) -> list[TriggerCase]:
    cases = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            cases.append(TriggerCase(row["prompt"], row.get("expected")))
    return cases


def choose_with_llm(llm: BaseChatModel, registry: SkillRegistry):
    catalog = registry.catalog()

    def choose(prompt: str) -> str | None:
        reply = str(llm.invoke(CHOOSE.format(catalog=catalog, prompt=prompt)).content).strip().lower()
        reply = reply.strip("`'\". ")
        return reply if reply in registry.skills else None

    return choose


def choose_with_keywords(registry: SkillRegistry, min_overlap: int = 2):
    """free baseline: word overlap with the description. your model router has to beat this"""

    def choose(prompt: str) -> str | None:
        hits = registry.search(prompt, limit=1)
        if not hits:
            return None
        from agentforge.utils.text import words

        overlap = len(set(words(prompt)) & set(words(hits[0].name + " " + hits[0].description)))
        return hits[0].name if overlap >= min_overlap else None

    return choose


@dataclass
class TriggerReport:
    accuracy: float
    per_skill: dict[str, dict[str, float]]
    mistakes: list[dict[str, str | None]]


def evaluate_triggers(choose, cases: list[TriggerCase]) -> TriggerReport:
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    mistakes = []
    correct = 0
    for case in cases:
        got = choose(case.prompt)
        if got == case.expected:
            correct += 1
            if got:
                tp[got] += 1
            continue
        mistakes.append({"prompt": case.prompt, "expected": case.expected, "got": got})
        if got:
            fp[got] += 1
        if case.expected:
            fn[case.expected] += 1
    per_skill = {}
    for name in sorted(set(tp) | set(fp) | set(fn)):
        precision = tp[name] / (tp[name] + fp[name]) if tp[name] + fp[name] else 0.0
        recall = tp[name] / (tp[name] + fn[name]) if tp[name] + fn[name] else 0.0
        per_skill[name] = {"precision": round(precision, 3), "recall": round(recall, 3)}
    return TriggerReport(round(correct / len(cases), 3), per_skill, mistakes)

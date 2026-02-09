from pathlib import Path

from fastapi.testclient import TestClient
from skill_eval import TriggerCase, choose_with_keywords, choose_with_llm, evaluate_triggers, load_cases
from skill_eval_api import app
from skill_loader import DEFAULT_LIBRARY, SkillRegistry

from agentforge.api.deps import get_llm
from agentforge.llm.fake import FakeChatModel

CASES = Path(__file__).resolve().parents[1] / "trigger_cases.jsonl"


def registry():
    return SkillRegistry.discover(DEFAULT_LIBRARY)


def test_cases_cover_known_skills_and_negatives():
    cases = load_cases(CASES)
    expected = {c.expected for c in cases}
    assert None in expected and expected - {None} <= set(registry().names())


def test_metrics_math():
    cases = [TriggerCase("a", "x"), TriggerCase("b", "x"), TriggerCase("c", "y"), TriggerCase("d", None)]
    answers = {"a": "x", "b": "y", "c": "y", "d": "x"}
    report = evaluate_triggers(lambda p: answers[p], cases)
    assert report.accuracy == 0.5
    assert report.per_skill["x"] == {"precision": 0.5, "recall": 0.5}
    assert report.per_skill["y"] == {"precision": 0.5, "recall": 1.0}
    assert {m["prompt"] for m in report.mistakes} == {"b", "d"}


def test_llm_chooser_parses_noise_and_unknown_names():
    reg = registry()
    choose = choose_with_llm(FakeChatModel.scripted(["`Code-Review`.", "made-up-skill", "none"]), reg)
    assert choose("p1") == "code-review"
    assert choose("p2") is None
    assert choose("p3") is None


def test_keyword_baseline_is_better_than_nothing():
    report = evaluate_triggers(choose_with_keywords(registry()), load_cases(CASES))
    assert report.accuracy >= 0.4


def test_a_perfect_router_scores_one():
    cases = load_cases(CASES)
    lookup = {c.prompt: c.expected for c in cases}
    assert evaluate_triggers(lambda p: lookup[p], cases).accuracy == 1.0


def test_api_model_endpoint_uses_the_model():
    app.dependency_overrides[get_llm] = lambda: FakeChatModel.scripted(["none"])
    body = TestClient(app).get("/trigger-eval/model").json()
    assert 0 < body["accuracy"] < 1
    assert "accuracy" in TestClient(app).get("/trigger-eval/baseline").json()
    app.dependency_overrides.clear()

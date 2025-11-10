import pytest

from agentforge.evaluation.dataset import EvalCase, load_cases
from agentforge.evaluation.metrics import contains_all, context_recall, exact_match, llm_judge, token_f1
from agentforge.evaluation.runner import evaluate
from agentforge.llm.fake import FakeChatModel


def test_metrics():
    assert exact_match("  Paris ", "paris") == 1.0
    assert token_f1("the capital is paris", "paris") == pytest.approx(0.4)
    assert token_f1("x", "y") == 0.0
    assert contains_all("Paris and Rome", ["paris", "berlin"]) == 0.5
    assert context_recall(["paris is big"], "paris big city") == pytest.approx(2 / 3)


def test_llm_judge_scales_and_handles_junk():
    assert llm_judge(FakeChatModel.scripted(['{"score": 5}']), "q", "a", "r") == 1.0
    assert llm_judge(FakeChatModel.scripted(['{"score": 1}']), "q", "a", "r") == 0.0
    assert llm_judge(FakeChatModel.scripted(["garbage"]), "q", "a", "r") == 0.0


def test_load_cases_skips_comments(tmp_path):
    f = tmp_path / "c.jsonl"
    f.write_text('# header\n{"id": "1", "question": "q", "reference": "r"}\n\n', encoding="utf-8")
    assert load_cases(f)[0].id == "1"
    f.write_text("{bad", encoding="utf-8")
    with pytest.raises(ValueError):
        load_cases(f)


def test_runner_collects_errors_and_means():
    cases = [EvalCase(id="a", question="1", reference="one"), EvalCase(id="b", question="2", reference="two")]

    def system(q: str) -> str:
        if q == "2":
            raise RuntimeError("boom")
        return "one"

    report = evaluate(cases, system, {"em": lambda c, a: exact_match(a, c.reference)})
    assert report.mean("em") == 1.0
    assert len(report.failures) == 1
    assert report.summary()["errors"] == 1.0

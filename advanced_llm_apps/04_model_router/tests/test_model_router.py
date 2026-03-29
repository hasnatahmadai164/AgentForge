import pytest
from fastapi.testclient import TestClient
from model_router import AllModelsFailed, BudgetExceeded, ModelRouter, ModelSpec, score_complexity
from model_router_api import app, get_router

from agentforge.llm.fake import FakeChatModel


class Boom(FakeChatModel):
    def _generate(self, *a, **k):
        raise RuntimeError("provider down")


def specs(small_llm=None, large_llm=None):
    return [
        ModelSpec("small", small_llm or FakeChatModel.scripted(["small says hi"]), 0, 0.15, 0.6),
        ModelSpec("large", large_llm or FakeChatModel.scripted(["large says hi"]), 1, 2.5, 10.0),
    ]


HARD = "Analyze the architecture trade-offs and compare both designs step by step. Why? How? What?"


def test_complexity_scoring_orders_prompts():
    assert score_complexity("hi there") < 0.1
    assert score_complexity(HARD) > 0.45
    assert score_complexity("```python\ndef f(x): return x\n```") >= 0.2


def test_easy_goes_small_hard_goes_large():
    r = ModelRouter(specs())
    assert r.route("what is 2 plus 2").model == "small"
    assert r.route(HARD).model == "large"


def test_fallback_when_first_choice_fails():
    r = ModelRouter(specs(small_llm=Boom()))
    out = r.route("simple question")
    assert out.model == "large"
    assert out.attempts == ["small: RuntimeError", "large: ok"]


def test_everything_failing_raises():
    r = ModelRouter(specs(Boom(), Boom()))
    with pytest.raises(AllModelsFailed, match="small: RuntimeError"):
        r.route("hello")


def test_cost_and_budget():
    r = ModelRouter(specs(), budget=0.0000001)
    first = r.route("hello there friend")
    assert first.cost > 0 and r.spent == first.cost
    with pytest.raises(BudgetExceeded):
        r.route("again")


def test_forced_model_and_unknown_model():
    r = ModelRouter(specs())
    assert r.route("hi", force_model="large").model == "large"
    with pytest.raises(ValueError):
        r.route("hi", force_model="nope")


def test_needs_models():
    with pytest.raises(ValueError):
        ModelRouter([])


def test_single_model_chain():
    only = ModelRouter([ModelSpec("only", FakeChatModel.scripted(["ok"]), 0)])
    assert only.route(HARD).model == "only"


def test_api():
    r = ModelRouter(specs(), budget=1.0)
    app.dependency_overrides[get_router] = lambda: r
    client = TestClient(app)
    body = client.post("/router/complete", json={"prompt": "hello"}).json()
    assert body["model"] == "small"
    assert client.post("/router/complete", json={"prompt": "hi", "model": "zzz"}).status_code == 422
    assert client.post("/router/score", json={"prompt": HARD}).json()["complexity"] > 0.45
    assert client.get("/router/usage").json()["models"] == ["small", "large"]
    r.budget = 0.0
    assert client.post("/router/complete", json={"prompt": "hello"}).status_code == 402
    app.dependency_overrides.clear()

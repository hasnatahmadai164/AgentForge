import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from llm_observability import SpanStore, Tracer, cost_of, price_for
from llm_observability_api import app, get_llm, get_store

from agentforge.llm.fake import FakeChatModel


class Ticker:
    def __init__(self, step=0.1):
        self.t, self.step = 0.0, step

    def __call__(self):
        self.t += self.step
        return self.t


def tracer():
    return Tracer(SpanStore(), clock=Ticker())


def test_longest_prefix_pricing():
    assert price_for("gpt-4o-mini-latest") == (0.15, 0.6)
    assert price_for("gpt-4o") == (2.5, 10.0)
    assert price_for("mystery") == (0.0, 0.0)
    assert cost_of("gpt-4o", 1_000_000, 1_000_000) == 12.5


def test_nested_spans_share_a_trace():
    t = tracer()
    with t.span("outer") as outer, t.span("inner") as inner:
        pass
    assert inner.parent_id == outer.span_id and inner.trace_id == outer.trace_id
    names = [r["name"] for r in t.store.trace(outer.trace_id)]
    assert names == ["outer", "inner"]


def test_sibling_traces_are_separate():
    t = tracer()
    with t.span("a") as a:
        pass
    with t.span("b") as b:
        pass
    assert a.trace_id != b.trace_id and len(t.store.recent_traces()) == 2


def test_errors_are_recorded_and_reraised():
    t = tracer()
    with pytest.raises(ValueError), t.span("boom") as s:
        raise ValueError("bad input")
    row = t.store.trace(s.trace_id)[0]
    assert row["error"] == "ValueError: bad input"
    assert t.store.recent_traces()[0]["has_error"] == 1


def test_llm_callback_records_tokens_and_cost():
    t = tracer()
    msg = AIMessage(content="hello", usage_metadata={"input_tokens": 1000, "output_tokens": 500, "total_tokens": 1500})
    llm = FakeChatModel.scripted([msg])
    with t.span("request") as root:
        llm.invoke("hi", config={"callbacks": [t.callback()]})
    spans = t.store.trace(root.trace_id)
    llm_span = [s for s in spans if s["kind"] == "llm"][0]
    assert llm_span["input_tokens"] == 1000 and llm_span["output_tokens"] == 500
    assert llm_span["parent_id"] == root.span_id and llm_span["duration_ms"] > 0


def test_summary_and_slowest():
    t = tracer()
    msg = AIMessage(content="x", usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15})
    llm = FakeChatModel.scripted([msg])
    for _ in range(3):
        llm.invoke("q", config={"callbacks": [t.callback()]})
    summary = t.store.summary()
    assert summary["models"][0]["calls"] == 3 and summary["models"][0]["input_tokens"] == 30
    assert len(t.store.slowest(2)) == 2


def test_llm_errors_become_error_spans():
    class Broken(FakeChatModel):
        def _generate(self, *a, **k):
            raise RuntimeError("provider down")

    t = tracer()
    with pytest.raises(RuntimeError):
        Broken().invoke("hi", config={"callbacks": [t.callback()]})
    assert t.store.summary()["models"][0]["errors"] == 1


def test_api():
    store = SpanStore()
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_llm] = lambda: FakeChatModel.scripted(["pong"])
    client = TestClient(app)
    out = client.post("/observe/ask", json={"question": "ping"}).json()
    assert out["answer"] == "pong"
    spans = client.get(f"/observe/traces/{out['trace_id']}").json()
    assert {s["kind"] for s in spans} == {"span", "llm"}
    assert client.get("/observe/traces/missing").status_code == 404
    assert len(client.get("/observe/traces").json()) == 1
    assert client.get("/observe/summary").json()["models"][0]["calls"] == 1
    assert client.get("/observe/slowest").status_code == 200
    app.dependency_overrides.clear()

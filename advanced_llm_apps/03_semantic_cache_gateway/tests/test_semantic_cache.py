from fastapi.testclient import TestClient
from semantic_cache import CachedGateway, SemanticCache
from semantic_cache_api import app, get_gateway

from agentforge.llm.fake import FakeChatModel, HashEmbeddings


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def gateway(replies, **kw):
    llm = FakeChatModel.scripted(replies)
    return CachedGateway(llm, SemanticCache(HashEmbeddings(), **kw)), llm


def test_exact_repeat_skips_the_model():
    gw, llm = gateway(["Paris", "Berlin"])
    assert gw.ask("What is the capital of France?")["cache"] == "miss"
    again = gw.ask("  what is the CAPITAL of france? ")
    assert again == {"answer": "Paris", "cache": "exact"}
    assert len(llm.calls) == 1


def test_close_question_hits_semantically():
    gw, llm = gateway(["Paris", "other"], threshold=0.7)
    gw.ask("what is the capital city of france")
    out = gw.ask("what is the capital of france")
    assert out["cache"] == "semantic" and out["answer"] == "Paris"
    assert len(llm.calls) == 1


def test_unrelated_question_misses():
    gw, llm = gateway(["Paris", "Fish stew"], threshold=0.9)
    gw.ask("capital of france")
    assert gw.ask("how do I cook a fish stew")["cache"] == "miss"
    assert len(llm.calls) == 2


def test_system_prompt_changes_the_scope():
    gw, llm = gateway(["a", "b"])
    gw.ask("hello world")
    gw.system = "You are a pirate."
    assert gw.ask("hello world")["cache"] == "miss"


def test_ttl_expiry():
    clock = Clock()
    gw, llm = gateway(["one", "two"], ttl=10, clock=clock)
    gw.ask("how tall is everest")
    clock.t = 11
    assert gw.ask("how tall is everest")["answer"] == "two"
    assert gw.cache.stats.evictions == 1


def test_capacity_evicts_oldest():
    clock = Clock()
    gw, _ = gateway(["a"], max_entries=2, clock=clock)
    for i, q in enumerate(["alpha question", "beta question", "gamma question"]):
        clock.t = i
        gw.ask(q)
    assert len(gw.cache.entries) == 2
    assert gw.cache.stats.evictions == 1


def test_empty_answers_are_not_cached():
    gw, llm = gateway(["", "real answer"])
    gw.ask("tell me something")
    assert gw.ask("tell me something")["answer"] == "real answer"


def test_bypass_and_stats():
    gw, llm = gateway(["x", "y"])
    gw.ask("same question here")
    assert gw.ask("same question here", use_cache=False)["cache"] == "miss"
    assert gw.cache.stats.hit_rate == 0.0


def test_api():
    gw, _ = gateway(["Paris"])
    app.dependency_overrides[get_gateway] = lambda: gw
    client = TestClient(app)
    client.post("/gateway/ask", json={"question": "capital of france?"})
    assert client.post("/gateway/ask", json={"question": "capital of france?"}).json()["cache"] == "exact"
    stats = client.get("/gateway/stats").json()
    assert stats["exact_hits"] == 1 and stats["hit_rate"] == 0.5
    assert client.delete("/gateway/cache").json() == {"cleared": 1}
    app.dependency_overrides.clear()

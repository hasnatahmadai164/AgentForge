import json

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from memory_service import MemoryAssistant, MemoryStore
from memory_service_api import app, get_assistant, get_store

from agentforge.llm.fake import FakeChatModel, HashEmbeddings


def facts(*items):
    return json.dumps({"facts": list(items)})


def bot(replies):
    store = MemoryStore(HashEmbeddings())
    return MemoryAssistant(FakeChatModel.scripted(replies), store), store


def test_users_are_isolated():
    store = MemoryStore(HashEmbeddings())
    store.add("ann", "Ann is vegetarian and avoids fish")
    store.add("bob", "Bob plays the cello every evening")
    assert [m.text for m in store.recall("ann", "what food does she eat")] == ["Ann is vegetarian and avoids fish"]
    assert all("cello" in m.text for m in store.recall("bob", "vegetarian fish food", min_score=0.0))


def test_duplicates_are_skipped():
    store = MemoryStore(HashEmbeddings())
    assert store.add("u", "likes green tea in the morning") is not None
    assert store.add("u", "likes green tea in the morning") is None
    assert len(store.all("u")) == 1


def test_chat_saves_then_recalls():
    b, store = bot(
        [
            AIMessage(content="Nice to meet you."),
            AIMessage(content=facts("User lives in Lisbon")),
            AIMessage(content="You live in Lisbon."),
            AIMessage(content=facts()),
        ]
    )
    first = b.chat("u1", "I live in Lisbon and work as a nurse")
    assert first["saved"] == ["User lives in Lisbon"]
    second = b.chat("u1", "where do I live? Lisbon")
    assert second["recalled"] == ["User lives in Lisbon"]
    assert second["saved"] == []


def test_bad_extraction_output_is_ignored():
    b, _ = bot([AIMessage(content="reply"), AIMessage(content="not json at all")])
    assert b.chat("u", "hello there")["saved"] == []


def test_fact_limits_and_types():
    b, _ = bot(["x"])
    b.llm = FakeChatModel.scripted([facts("a" * 400, 5, "ok fact one", "ok fact two")])
    assert b.extract_facts("hi") == ["ok fact one", "ok fact two"]


def test_forget_flow():
    store = MemoryStore(HashEmbeddings())
    m = store.add("u", "prefers dark roast coffee")
    assert store.forget("other", m.id) is False
    assert store.forget("u", m.id) is True
    store.add("u", "owns a red bicycle")
    assert store.forget_all("u") == 1


def test_api():
    b, store = bot([AIMessage(content="hi"), AIMessage(content=facts("User keeps bees"))])
    app.dependency_overrides[get_assistant] = lambda: b
    app.dependency_overrides[get_store] = lambda: store
    client = TestClient(app)
    out = client.post("/memory/chat", json={"user_id": "kim", "message": "I keep bees on my roof"}).json()
    assert out["saved"] == ["User keeps bees"]
    listed = client.get("/memory/kim").json()
    assert len(listed) == 1
    assert client.delete(f"/memory/kim/{listed[0]['id']}").status_code == 204
    assert client.delete("/memory/kim/missing").status_code == 404
    assert client.post("/memory/chat", json={"user_id": "bad id!", "message": "x"}).status_code == 422
    app.dependency_overrides.clear()

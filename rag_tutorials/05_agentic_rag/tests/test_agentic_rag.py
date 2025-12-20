from agentic_rag import AgenticRAG
from agentic_rag_api import app, get_rag
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

TEXTS = ["Orbit keeps raw events for 90 days and daily aggregates for 3 years."]


def build(replies):
    rag = AgenticRAG(FakeChatModel.scripted(replies), HashEmbeddings(), max_rewrites=2)
    rag.ingest(documents_from_texts(TEXTS))
    return rag


def test_small_talk_skips_retrieval():
    rag = build(["DIRECT", "Hello! How can I help?"])
    out = rag.ask("hi there")
    assert out["trace"] == ["route:direct", "direct_answer"]
    assert out["sources"] == []


def test_happy_path_retrieves_grades_and_answers():
    rag = build(["RETRIEVE", "yes", "90 days [1]"])
    out = rag.ask("how long are raw events kept?")
    assert out["trace"][-1] == "generate" and out["answer"] == "90 days [1]"
    assert out["sources"]


def test_rewrites_query_after_bad_grade():
    rag = build(["RETRIEVE", "no", "event retention period", "yes", "90 days [1]"])
    out = rag.ask("how long do you keep stuff?")
    assert [t.split(":")[0] for t in out["trace"]] == [
        "route",
        "retrieve",
        "grade",
        "rewrite",
        "retrieve",
        "grade",
        "generate",
    ]


def test_gives_up_after_max_rewrites():
    rag = build(["RETRIEVE", "no", "q1", "no", "q2", "no"])
    out = rag.ask("something unrelated")
    assert out["trace"][-1] == "give_up" and "could not find" in out["answer"]


def test_api():
    rag = build(["RETRIEVE", "yes", "3 years [1]"])
    app.dependency_overrides[get_rag] = lambda: rag
    res = TestClient(app).post("/agentic/ask", json={"question": "how long are aggregates kept?"})
    assert res.json()["answer"] == "3 years [1]"
    app.dependency_overrides.clear()

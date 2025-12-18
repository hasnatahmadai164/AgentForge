from conversational_rag import ConversationalRAG
from conversational_rag_api import app, get_rag
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

TEXTS = [
    "The Orbit free plan allows 100 requests per minute.",
    "The Orbit team plan allows 1000 requests per minute and costs 49 dollars.",
]


def build(replies):
    rag = ConversationalRAG(FakeChatModel.scripted(replies), HashEmbeddings())
    rag.ingest(documents_from_texts(TEXTS))
    return rag


def test_first_turn_is_not_rewritten():
    llm_replies = ["The free plan allows 100 [1]."]
    rag = build(llm_replies)
    answer, standalone = rag.ask("s", "what does the free plan allow?")
    assert standalone == "what does the free plan allow?"
    assert len(rag.llm.calls) == 1 and answer.text.startswith("The free")


def test_followup_is_condensed_before_retrieval():
    rag = build(["free is 100 [1]", "What does the team plan cost?", "49 dollars [1]"])
    rag.ask("s", "what does the free plan allow?")
    answer, standalone = rag.ask("s", "and the team plan cost?")
    assert standalone == "What does the team plan cost?"
    assert "team plan" in answer.sources[0].snippet


def test_sessions_do_not_leak():
    rag = build(["a [1]", "b [1]"])
    rag.ask("one", "free plan limits?")
    _, standalone = rag.ask("two", "team plan limits?")
    assert standalone == "team plan limits?"


def test_api_and_forget():
    rag = build(["a [1]", "Rewritten question", "b [1]"])
    app.dependency_overrides[get_rag] = lambda: rag
    client = TestClient(app)
    client.post("/convo/u/ask", json={"question": "free plan limit?"})
    body = client.post("/convo/u/ask", json={"question": "and the team?"}).json()
    assert body["standalone_question"] == "Rewritten question"
    assert client.delete("/convo/u").status_code == 204
    assert "u" not in rag.sessions
    app.dependency_overrides.clear()

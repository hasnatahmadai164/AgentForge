from corrective_rag import CorrectiveRAG
from corrective_rag_api import app, get_rag
from fastapi.testclient import TestClient
from langchain_core.documents import Document

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

TEXTS = ["Orbit supports SAML single sign on on the enterprise plan.", "Orbit stores events in Postgres."]


def build(replies, search=None):
    kwargs = {"fallback_search": search} if search else {}
    rag = CorrectiveRAG(FakeChatModel.scripted(replies), HashEmbeddings(), **kwargs)
    rag.ingest(documents_from_texts(TEXTS))
    return rag


def test_irrelevant_docs_are_dropped():
    rag = build(['{"grades": ["yes", "no"]}', "SAML on enterprise [1]"])
    out = rag.ask("does orbit support sso?")
    assert out["trace"][1].startswith("grade:1/2") and not out["used_fallback"]
    assert len(out["sources"]) == 1


def test_fallback_search_when_nothing_relevant():
    web = [Document(page_content="Web says: Orbit was founded recently.", metadata={"source": "web"})]
    rag = build(['{"grades": ["no", "no"]}', "orbit founding query", "Founded recently [1]"], search=lambda q: web)
    out = rag.ask("when was orbit founded?")
    assert out["used_fallback"] and out["sources"][0]["source"] == "web"


def test_no_context_anywhere_says_so():
    rag = build(['{"grades": ["no", "no"]}', "some query"])
    out = rag.ask("what is the meaning of life?")
    assert "could not find" in out["answer"] and out["trace"][-1] == "generate:empty"


def test_broken_grader_keeps_everything():
    rag = build(["not json", "answer [1]"])
    out = rag.ask("orbit database?")
    assert out["trace"][1] == "grade:2/2"


def test_api():
    rag = build(['{"grades": ["yes", "yes"]}', "ok [1]"])
    app.dependency_overrides[get_rag] = lambda: rag
    assert TestClient(app).post("/crag/ask", json={"question": "where are events stored?"}).json()["answer"] == "ok [1]"
    app.dependency_overrides.clear()

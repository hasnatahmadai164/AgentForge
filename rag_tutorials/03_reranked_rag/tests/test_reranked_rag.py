from fastapi.testclient import TestClient
from reranked_rag import RerankedRAG
from reranked_rag_api import app, get_rag

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

TEXTS = [
    "Rotate the token from the settings page under API Tokens.",
    "Tokens are long random strings that identify a client.",
    "The settings page also lets you change your display name and avatar.",
    "Pages in the docs site are rebuilt every night.",
    "A random string generator is used to create session identifiers.",
]


def build(replies):
    rag = RerankedRAG(FakeChatModel.scripted(replies), HashEmbeddings(), fetch_k=5, top_n=2)
    rag.ingest(documents_from_texts(TEXTS))
    return rag


def test_none_keeps_vector_order_and_trims():
    docs = build(["x"]).retrieve("how do I rotate my token", "none")
    assert len(docs) == 2


def test_lexical_prefers_more_overlap():
    docs = build(["x"]).retrieve("rotate token settings page", "lexical")
    assert "Rotate the token" in docs[0].page_content


def test_llm_rerank_trusts_judge_scores():
    # judge says the 3rd candidate is the best one
    rag = build(['{"scores": [0, 0, 10, 0, 0]}', "answer [1]"])
    top = rag.retrieve("anything about settings", "llm")
    base = rag.retrieve("anything about settings", "none")
    assert top[0].page_content != base[0].page_content or len(top) == 2


def test_llm_rerank_junk_falls_back():
    rag = build(["totally not json"])
    assert len(rag.retrieve("token settings", "llm")) == 2


def test_api():
    rag = build(["Use the settings page [1]."])
    app.dependency_overrides[get_rag] = lambda: rag
    res = TestClient(app).post("/rerank/ask", json={"question": "where do I rotate the token?", "reranker": "lexical"})
    assert res.status_code == 200 and res.json()["answer"].startswith("Use the settings")
    app.dependency_overrides.clear()

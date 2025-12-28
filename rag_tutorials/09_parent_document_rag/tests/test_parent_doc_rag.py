from fastapi.testclient import TestClient
from parent_doc_rag import ParentDocumentRAG
from parent_doc_rag_api import app, get_rag

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

LONG = (
    "Section one talks about onboarding and laptops. " * 12
    + "The vault passphrase rotation happens every ninety days for all admins. "
    + "Section three covers holidays and leave balances. " * 12
)


def build(reply="ok [1]"):
    rag = ParentDocumentRAG(FakeChatModel.scripted([reply]), HashEmbeddings(), parent_size=600, child_size=120)
    rag.ingest(documents_from_texts([LONG]))
    return rag


def test_children_outnumber_parents():
    rag = build()
    assert len(rag.parents) >= 2
    child_count = len(rag.children_store.store) if hasattr(rag.children_store, "store") else 0
    assert child_count > len(rag.parents)


def test_retrieval_returns_big_parent_not_small_child():
    rag = build()
    hit = rag.retrieve("how often does the vault passphrase rotate", k=1)[0]
    assert "vault passphrase" in hit.page_content
    assert len(hit.page_content) > 120


def test_parents_are_deduplicated():
    rag = build()
    docs = rag.retrieve("section onboarding laptops", k=5)
    ids = [d.metadata["chunk_id"] for d in docs]
    assert len(ids) == len(set(ids))


def test_api():
    rag = build("every ninety days [1]")
    app.dependency_overrides[get_rag] = lambda: rag
    body = TestClient(app).post("/parent/ask", json={"question": "vault passphrase rotation?", "k": 1}).json()
    assert body["answer"].startswith("every ninety")
    app.dependency_overrides.clear()

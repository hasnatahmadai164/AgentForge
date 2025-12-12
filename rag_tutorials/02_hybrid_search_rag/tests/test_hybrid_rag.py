from fastapi.testclient import TestClient
from hybrid_rag import HybridRAG
from hybrid_rag_api import app, get_rag

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

TEXTS = [
    "Error E4021 means the upload token expired. Request a new token and retry.",
    "If a login keeps failing, clear your browser cookies and try again later.",
    "Billing questions are handled by the finance team during business hours.",
    "Our uptime target is 99.9 percent measured monthly across all regions.",
]


def build():
    rag = HybridRAG(FakeChatModel.scripted(["Request a new token [1]."]), HashEmbeddings())
    rag.ingest(documents_from_texts(TEXTS))
    return rag


def test_bm25_nails_exact_error_code():
    rag = build()
    assert "E4021" in rag.retrieve("E4021", k=1, mode="bm25")[0].page_content


def test_hybrid_contains_what_each_side_found():
    rag = build()
    trace = rag.trace("what does error E4021 mean", k=3)
    assert set(trace["hybrid"]) >= {trace["bm25"][0]}
    assert len(trace["hybrid"]) <= 3


def test_all_modes_answer():
    rag = build()
    for mode in ("vector", "bm25", "hybrid"):
        assert rag.ask("E4021 token", mode=mode).text.startswith("Request")


def test_api_modes_and_trace():
    app.dependency_overrides[get_rag] = build
    client = TestClient(app)
    body = client.post("/hybrid/ask", json={"question": "E4021 token expired", "mode": "bm25"}).json()
    assert body["mode"] == "bm25" and body["sources"]
    assert set(client.get("/hybrid/trace", params={"question": "uptime"}).json()) == {"vector", "bm25", "hybrid"}
    assert client.post("/hybrid/ask", json={"question": "x y z", "mode": "nope"}).status_code == 422
    app.dependency_overrides.clear()

from pathlib import Path

from basic_rag import BasicRAG
from basic_rag_api import app, get_rag
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel, HashEmbeddings

SAMPLES = Path(__file__).resolve().parents[3] / "data" / "sample_docs"


def make(reply="Leave is 24 days [1]."):
    return BasicRAG(FakeChatModel.scripted([reply]), HashEmbeddings())


def test_ingest_and_retrieve_right_file():
    rag = make()
    assert rag.ingest_directory(SAMPLES) > 5
    top = rag.retrieve("how many days of paid leave do employees get", k=1)[0]
    assert top.metadata["source"] == "company_handbook.md"


def test_answer_carries_sources():
    rag = make("The tower is in Paris [1].")
    rag.ingest_texts(["The Eiffel Tower is in Paris.", "Bananas have potassium."])
    out = rag.ask("where is the eiffel tower?", k=2)
    assert out.text.startswith("The tower")
    assert out.sources and "Paris" in out.sources[0].snippet


def test_empty_index_does_not_call_model():
    llm = FakeChatModel.scripted(["should not run"])
    out = BasicRAG(llm, HashEmbeddings()).ask("anything at all?")
    assert "could not find" in out.text and llm.calls == []


def test_api_ingest_then_ask():
    rag = make("Rate limit is 100 per minute [1].")
    app.dependency_overrides[get_rag] = lambda: rag
    client = TestClient(app)
    assert (
        client.post("/rag/ingest", json={"texts": ["The free plan allows 100 requests per minute."]}).json()[
            "chunks_added"
        ]
        == 1
    )
    body = client.post("/rag/ask", json={"question": "what is the free plan rate limit?"}).json()
    assert "100" in body["answer"] and body["sources"][0]["id"] == 1
    assert client.post("/rag/ask", json={"question": "hi"}).status_code == 422
    app.dependency_overrides.clear()

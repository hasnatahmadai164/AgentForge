import httpx
from fastapi.testclient import TestClient
from local_rag import LocalRAG, check_ollama, local_settings
from local_rag_api import app, get_rag

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts


def fake_ollama(models):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"name": m} for m in models]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_settings_force_ollama():
    s = local_settings()
    assert s.provider == "ollama" and s.active_chat_model == "llama3.1"


def test_ready_when_models_pulled_with_tags():
    status = check_ollama(local_settings(), fake_ollama(["llama3.1:latest", "nomic-embed-text:latest"]))
    assert status.ready and status.missing == []


def test_reports_missing_model():
    status = check_ollama(local_settings(), fake_ollama(["llama3.1:latest"]))
    assert not status.ready and status.missing == ["nomic-embed-text"]


def test_unreachable_server():
    def boom(request):
        raise httpx.ConnectError("refused")

    status = check_ollama(local_settings(), httpx.Client(transport=httpx.MockTransport(boom)))
    assert not status.reachable and not status.ready


def test_index_survives_restart(tmp_path):
    path = tmp_path / "idx.jsonl"
    first = LocalRAG(FakeChatModel.scripted(["x"]), HashEmbeddings(), path)
    first.ingest(documents_from_texts(["Ollama runs models on your own machine."]))
    again = LocalRAG(FakeChatModel.scripted(["runs locally [1]"]), HashEmbeddings(), path)
    out = again.ask("where does ollama run models?")
    assert out.sources and "own machine" in out.sources[0].snippet


def test_api_ask(tmp_path):
    rag = LocalRAG(FakeChatModel.scripted(["local answer [1]"]), HashEmbeddings(), tmp_path / "i.jsonl")
    rag.ingest(documents_from_texts(["Local models keep data private."]))
    app.dependency_overrides[get_rag] = lambda: rag
    res = TestClient(app).post("/local/ask", json={"question": "is data private?"})
    assert res.json()["answer"] == "local answer [1]"
    app.dependency_overrides.clear()

from fastapi.testclient import TestClient
from self_rag import SelfRAG
from self_rag_api import app, get_rag

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.loaders import documents_from_texts

TEXTS = ["Voyager 1 left the heliosphere in 2012.", "The ISS orbits about 400 kilometres above Earth."]


def build(replies, **kw):
    rag = SelfRAG(FakeChatModel.scripted(replies), HashEmbeddings(), **kw)
    rag.ingest(documents_from_texts(TEXTS))
    return rag


def test_clean_pass_makes_three_model_calls():
    rag = build(["Voyager left in 2012 [1]", "yes", "yes"])
    out = rag.ask("when did voyager 1 leave the heliosphere?")
    assert out["reflections"] == ["grounded:True", "useful:True"]
    assert len(rag.llm.calls) == 3


def test_ungrounded_answer_is_regenerated_once():
    rag = build(["Voyager left in 1999 [1]", "no", "Voyager left in 2012 [1]", "yes", "yes"])
    out = rag.ask("when did voyager leave?")
    assert out["answer"].endswith("2012 [1]")
    assert out["reflections"][0] == "grounded:False"


def test_regeneration_is_capped():
    rag = build(["bad [1]", "no", "still bad [1]", "no", "yes"], max_regenerations=1)
    out = rag.ask("question about voyager")
    assert out["answer"] == "still bad [1]"


def test_off_topic_answer_triggers_new_search():
    rag = build(["unrelated [1]", "yes", "no", "iss altitude", "about 400 km [1]", "yes", "yes"], max_rewrites=1)
    out = rag.ask("how high does the iss fly?")
    assert any(r.startswith("rewrite:iss altitude") for r in out["reflections"])
    assert out["answer"].startswith("about 400")


def test_api():
    rag = build(["ok [1]", "yes", "yes"])
    app.dependency_overrides[get_rag] = lambda: rag
    assert TestClient(app).post("/selfrag/ask", json={"question": "voyager when?"}).json()["answer"] == "ok [1]"
    app.dependency_overrides.clear()

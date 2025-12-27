import json

from fastapi.testclient import TestClient
from graph_rag import GraphRAG
from graph_rag_api import app, get_rag

from agentforge.llm.fake import FakeChatModel
from agentforge.rag.loaders import documents_from_texts

TRIPLES = {
    "triples": [
        ["Marie Curie", "won", "Nobel Prize in Physics"],
        ["Marie Curie", "discovered", "polonium"],
        ["polonium", "named after", "Poland"],
    ]
}


def build(extra=None):
    llm = FakeChatModel.scripted([json.dumps(TRIPLES), *(extra or ["Curie discovered polonium [1]"])])
    rag = GraphRAG(llm)
    rag.ingest(documents_from_texts(["Marie Curie won the Nobel Prize and discovered polonium, named after Poland."]))
    return rag


def test_graph_is_built_from_triples():
    rag = build()
    assert rag.graph.number_of_edges() == 3
    assert "marie curie" in rag.graph.nodes


def test_entities_found_in_question():
    rag = build()
    assert rag.find_entities("What did Marie Curie discover?") == ["marie curie"]
    assert rag.find_entities("tell me about bananas") == []


def test_one_hop_reaches_direct_neighbours_only():
    rag = build()
    facts, _ = rag.neighbourhood(["marie curie"])
    lines = {f.line() for f in facts}
    assert "marie curie -[discovered]-> polonium" in lines
    assert not any("poland" in line and "marie" not in line and "polonium" not in line for line in lines)


def test_two_hops_reach_further():
    rag = build()
    rag.hops = 2
    facts, _ = rag.neighbourhood(["marie curie"])
    assert any(f.obj == "poland" for f in facts)


def test_answer_includes_graph_facts_as_context():
    rag = build()
    answer, facts = rag.ask("what did marie curie discover?")
    assert answer.text.startswith("Curie discovered")
    last_prompt = str(rag.llm.calls[-1][-1].content)
    assert "marie curie -[discovered]-> polonium" in last_prompt


def test_bad_extraction_is_skipped():
    rag = GraphRAG(FakeChatModel.scripted(["garbage"]))
    assert rag.ingest(documents_from_texts(["some text here"])) == 0


def test_api():
    rag = build()
    app.dependency_overrides[get_rag] = lambda: rag
    client = TestClient(app)
    assert "polonium" in client.get("/graphrag/entities").json()
    body = client.post("/graphrag/ask", json={"question": "what did marie curie discover?"}).json()
    assert body["facts"]
    app.dependency_overrides.clear()

import json
from pathlib import Path

from deep_research import CorpusSearcher, DeepResearcher
from deep_research_api import app, get_researcher
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel
from agentforge.rag.loaders import load_directory

DOCS = load_directory(Path(__file__).resolve().parents[3] / "data" / "sample_docs")


def llm(subs, gaps=None):
    gap_queue = list(gaps or [])

    def responder(messages):
        blob = "\n".join(str(m.content) for m in messages)
        if "[plan]" in blob:
            return json.dumps({"questions": subs})
        if "[review]" in blob:
            return json.dumps({"missing": gap_queue.pop(0) if gap_queue else []})
        if "[summarize]" in blob:
            sub = blob.split("Sub question:")[1].split("\n")[0].strip()
            return f"notes about {sub}"
        return "REPORT [1] [2]"

    return FakeChatModel(responder=responder)


def test_each_subquestion_is_researched_and_report_written():
    r = DeepResearcher(
        llm(["who was first in space", "how high does the international space station orbit"]), CorpusSearcher(DOCS)
    )
    out = r.run("tell me about early spaceflight")
    assert out["report"] == "REPORT [1] [2]" and out["rounds"] == 1
    assert {n["question"] for n in out["notes"]} == {
        "who was first in space",
        "how high does the international space station orbit",
    }
    assert all("space_exploration.md" in n["sources"] for n in out["notes"])


def test_gaps_trigger_a_second_round_once():
    model = llm(["who was first in space"], gaps=[["how long was the first flight"], ["never asked"]])
    out = DeepResearcher(model, CorpusSearcher(DOCS), max_rounds=2).run("early spaceflight")
    questions = [n["question"] for n in out["notes"]]
    assert questions == ["who was first in space", "how long was the first flight"]
    assert out["rounds"] == 2


def test_repeated_questions_are_not_researched_twice():
    model = llm(["who was first in space"], gaps=[["who was first in space"]])
    out = DeepResearcher(model, CorpusSearcher(DOCS), max_rounds=3).run("early spaceflight")
    assert len(out["notes"]) == 1


def test_breadth_caps_subquestions():
    model = llm(["a", "b", "c", "d", "e"])
    out = DeepResearcher(model, lambda q: [], breadth=2).run("a broad question here")
    assert len(out["notes"]) == 2


def test_no_search_results_still_produces_a_report():
    out = DeepResearcher(llm(["unanswerable thing"]), lambda q: []).run("something obscure")
    assert out["notes"][0]["sources"] == [] and out["report"]


def test_api():
    app.dependency_overrides[get_researcher] = lambda: DeepResearcher(
        llm(["who was first in space"]), CorpusSearcher(DOCS)
    )
    res = TestClient(app).post("/research/run", json={"question": "history of spaceflight"})
    assert res.status_code == 200 and res.json()["notes"]
    app.dependency_overrides.clear()

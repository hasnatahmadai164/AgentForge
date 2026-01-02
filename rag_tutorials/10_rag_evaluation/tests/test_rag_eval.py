from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from rag_eval import RagCase, evaluate_answers, evaluate_retrieval, first_hit_rank, load_cases, sweep_chunk_sizes
from rag_eval_api import app

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.answer import generate_answer
from agentforge.rag.loaders import load_directory
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store

HERE = Path(__file__).resolve().parents[1]
DOCS = load_directory(HERE.parents[1] / "data" / "sample_docs")


def test_first_hit_rank():
    docs = [Document(page_content="a", metadata={"source": "x"}), Document(page_content="b", metadata={"source": "y"})]
    assert first_hit_rank(docs, ["y"]) == 2
    assert first_hit_rank(docs, ["z"]) is None


def test_metrics_on_a_fake_retriever():
    good = Document(page_content="g", metadata={"source": "good"})
    bad = Document(page_content="b", metadata={"source": "bad"})
    cases = [RagCase("1", "q1", "r", ["good"]), RagCase("2", "q2", "r", ["good"]), RagCase("3", "q3", "r", ["nowhere"])]
    results = {"q1": [good, bad], "q2": [bad, good], "q3": [bad]}
    report = evaluate_retrieval(lambda q, k: results[q][:k], cases, ks=(1, 2))
    assert report.hit_rate == {1: 1 / 3, 2: 2 / 3}
    assert abs(report.mrr - (1 + 0.5 + 0) / 3) < 1e-9
    assert report.misses == ["3"]


def test_bundled_cases_are_found_by_a_basic_retriever():
    cases = load_cases(HERE / "eval_cases.jsonl")
    store = build_vector_store(split_documents(DOCS, 400, 50), HashEmbeddings())
    report = evaluate_retrieval(lambda q, k: store.similarity_search(q, k=k), cases, ks=(3,))
    assert report.hit_rate[3] >= 0.75, report.misses


def test_answer_metrics_run_end_to_end():
    cases = load_cases(HERE / "eval_cases.jsonl")[:2]
    store = build_vector_store(split_documents(DOCS, 400, 50), HashEmbeddings())
    llm = FakeChatModel.scripted(["24 days of paid leave per year [1]"])
    scores = evaluate_answers(lambda q: generate_answer(llm, q, store.similarity_search(q, k=3)), cases)
    assert 0 <= scores["answer_f1"] <= 1 and 0 <= scores["context_recall"] <= 1


def test_sweep_reports_each_chunk_size():
    cases = load_cases(HERE / "eval_cases.jsonl")
    out = sweep_chunk_sizes(DOCS, HashEmbeddings(), cases, chunk_sizes=(200, 800))
    assert set(out) == {200, 800}
    assert out[200]["chunks"] > out[800]["chunks"]


def test_api_sweep():
    from agentforge.api.deps import get_embedder

    app.dependency_overrides[get_embedder] = lambda: HashEmbeddings()
    res = TestClient(app).post("/eval/sweep", json={"chunk_sizes": [300], "ks": [1, 3]})
    assert res.status_code == 200 and "300" in res.json()
    app.dependency_overrides.clear()

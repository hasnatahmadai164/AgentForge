import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from agentforge.evaluation.metrics import context_recall, token_f1
from agentforge.rag.answer import RagAnswer
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store


@dataclass
class RagCase:
    id: str
    question: str
    reference: str
    relevant_sources: list[str] = field(default_factory=list)


def load_cases(path: str | Path) -> list[RagCase]:
    cases = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            cases.append(RagCase(**json.loads(line)))
    return cases


def first_hit_rank(docs: list[Document], relevant: list[str]) -> int | None:
    for rank, doc in enumerate(docs, start=1):
        if doc.metadata.get("source") in relevant:
            return rank
    return None


@dataclass
class RetrievalReport:
    hit_rate: dict[int, float]
    mrr: float
    misses: list[str]

    def as_dict(self) -> dict:
        return {
            "hit_rate": {f"@{k}": round(v, 3) for k, v in self.hit_rate.items()},
            "mrr": round(self.mrr, 3),
            "misses": self.misses,
        }


def evaluate_retrieval(
    retrieve: Callable[[str, int], list[Document]], cases: list[RagCase], ks: tuple[int, ...] = (1, 3, 5)
) -> RetrievalReport:
    deepest = max(ks)
    ranks: list[int | None] = []
    for case in cases:
        ranks.append(first_hit_rank(retrieve(case.question, deepest), case.relevant_sources))
    hit_rate = {k: sum(1 for r in ranks if r is not None and r <= k) / len(cases) for k in ks}
    mrr = sum(1 / r for r in ranks if r) / len(cases)
    misses = [c.id for c, r in zip(cases, ranks, strict=True) if r is None]
    return RetrievalReport(hit_rate, mrr, misses)


def evaluate_answers(ask: Callable[[str], RagAnswer], cases: list[RagCase]) -> dict[str, float]:
    f1s, recalls = [], []
    for case in cases:
        out = ask(case.question)
        f1s.append(token_f1(out.text, case.reference))
        recalls.append(context_recall([d.page_content for d in out.used_docs], case.reference))
    return {"answer_f1": round(sum(f1s) / len(f1s), 3), "context_recall": round(sum(recalls) / len(recalls), 3)}


def sweep_chunk_sizes(
    docs: list[Document],
    embeddings: Embeddings,
    cases: list[RagCase],
    chunk_sizes: tuple[int, ...] = (200, 400, 800),
    ks: tuple[int, ...] = (1, 3, 5),
) -> dict[int, dict]:
    """retrieval only, so it is free to run. compare chunk sizes before you commit to one"""
    results = {}
    for size in chunk_sizes:
        chunks = split_documents(docs, size, size // 8)
        store = build_vector_store(chunks, embeddings)
        report = evaluate_retrieval(lambda q, k, s=store: s.similarity_search(q, k=k), cases, ks)
        results[size] = {"chunks": len(chunks), **report.as_dict()}
    return results

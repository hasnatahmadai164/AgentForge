from collections import defaultdict
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict, Field, PrivateAttr

from agentforge.utils.text import words


def doc_key(doc: Document) -> str:
    return str(doc.metadata.get("chunk_id") or hash(doc.page_content))


def reciprocal_rank_fusion(
    rankings: list[list[Document]], k: int = 60, weights: list[float] | None = None
) -> list[Document]:
    """merge several ranked lists, score = sum(weight / (k + rank))"""
    weights = weights or [1.0] * len(rankings)
    scores: dict[str, float] = defaultdict(float)
    by_key: dict[str, Document] = {}
    for ranking, weight in zip(rankings, weights, strict=True):
        for rank, doc in enumerate(ranking, start=1):
            key = doc_key(doc)
            scores[key] += weight / (k + rank)
            by_key.setdefault(key, doc)
    ordered = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [by_key[key] for key in ordered]


class BM25Retriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    docs: list[Document]
    k: int = 4
    _index: Any = PrivateAttr(default=None)

    def model_post_init(self, __context: Any) -> None:
        from rank_bm25 import BM25Okapi

        corpus = [words(d.page_content) or ["_"] for d in self.docs]
        self._index = BM25Okapi(corpus)

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        terms = words(query)
        scores = self._index.get_scores(terms)
        # on tiny corpora bm25 idf is zero for every term, so fall back to counting shared words
        overlap = [len(set(terms) & set(words(d.page_content))) for d in self.docs]
        ranked = sorted(range(len(self.docs)), key=lambda i: (scores[i], overlap[i]), reverse=True)
        return [self.docs[i] for i in ranked[: self.k] if scores[i] > 0 or overlap[i] > 0]


class HybridRetriever(BaseRetriever):
    """fuse any number of retrievers with reciprocal rank fusion"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    retrievers: list[BaseRetriever]
    weights: list[float] | None = None
    k: int = 4
    rrf_k: int = 60
    fetch_k: int = Field(default=12)

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        rankings = [r.invoke(query) for r in self.retrievers]
        fused = reciprocal_rank_fusion(rankings, k=self.rrf_k, weights=self.weights)
        return fused[: self.k]

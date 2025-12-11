from typing import Literal

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.retrievers import BM25Retriever, HybridRetriever
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store

Mode = Literal["vector", "bm25", "hybrid"]


class HybridRAG:
    """dense search finds meaning, bm25 finds exact words (ids, names, error codes). fuse both"""

    def __init__(
        self, llm: BaseChatModel, embeddings: Embeddings, vector_weight: float = 1.0, bm25_weight: float = 1.0
    ):
        self.llm = llm
        self.embeddings = embeddings
        self.weights = [vector_weight, bm25_weight]
        self.chunks: list[Document] = []
        self._store = build_vector_store([], embeddings)

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 500, 60)
        self._store.add_documents(chunks)
        self.chunks.extend(chunks)
        return len(chunks)

    def _retrievers(self, k: int) -> tuple:
        vector = self._store.as_retriever(search_kwargs={"k": k})
        bm25 = BM25Retriever(docs=self.chunks, k=k)
        return vector, bm25

    def retrieve(self, question: str, k: int = 4, mode: Mode = "hybrid") -> list[Document]:
        vector, bm25 = self._retrievers(max(k, 8))
        if mode == "vector":
            return vector.invoke(question)[:k]
        if mode == "bm25":
            return bm25.invoke(question)[:k]
        return HybridRetriever(retrievers=[vector, bm25], weights=self.weights, k=k).invoke(question)

    def trace(self, question: str, k: int = 4) -> dict[str, list[str]]:
        """which chunks each retriever liked, handy for seeing why fusion helps"""
        return {
            m: [d.metadata["chunk_id"] for d in self.retrieve(question, k, m)] for m in ("vector", "bm25", "hybrid")
        }

    def ask(self, question: str, k: int = 4, mode: Mode = "hybrid") -> RagAnswer:
        return generate_answer(self.llm, question, self.retrieve(question, k, mode))

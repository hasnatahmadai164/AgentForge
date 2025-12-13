from typing import Literal

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.rerank import lexical_rerank, llm_rerank
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store

Reranker = Literal["none", "lexical", "llm"]


class RerankedRAG:
    """pull a wide net with cheap vector search, then spend effort ordering the candidates"""

    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, fetch_k: int = 12, top_n: int = 4):
        self.llm = llm
        self.fetch_k = fetch_k
        self.top_n = top_n
        self.store = build_vector_store([], embeddings)

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 450, 50)
        self.store.add_documents(chunks)
        return len(chunks)

    def retrieve(self, question: str, reranker: Reranker = "lexical") -> list[Document]:
        candidates = self.store.similarity_search(question, k=self.fetch_k)
        if reranker == "lexical":
            return lexical_rerank(question, candidates, self.top_n)
        if reranker == "llm":
            return llm_rerank(self.llm, question, candidates, self.top_n)
        return candidates[: self.top_n]

    def ask(self, question: str, reranker: Reranker = "lexical") -> RagAnswer:
        return generate_answer(self.llm, question, self.retrieve(question, reranker))

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.vectorstores import VectorStore

from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.loaders import documents_from_texts, load_directory
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store


class BasicRAG:
    """load, split, embed, retrieve, answer. nothing fancy on purpose"""

    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, chunk_size: int = 600, overlap: int = 80):
        self.llm = llm
        self.embeddings = embeddings
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.store: VectorStore = build_vector_store([], embeddings)
        self.chunk_count = 0

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, self.chunk_size, self.overlap)
        self.store.add_documents(chunks)
        self.chunk_count += len(chunks)
        return len(chunks)

    def ingest_texts(self, texts: list[str]) -> int:
        return self.ingest(documents_from_texts(texts))

    def ingest_directory(self, path: str | Path) -> int:
        return self.ingest(load_directory(path))

    def retrieve(self, question: str, k: int = 4) -> list[Document]:
        return self.store.similarity_search(question, k=k)

    def ask(self, question: str, k: int = 4) -> RagAnswer:
        return generate_answer(self.llm, question, self.retrieve(question, k))

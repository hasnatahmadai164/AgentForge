from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store


class ParentDocumentRAG:
    """search with small chunks (precise), but hand the model the bigger parent chunk (enough context)"""

    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, parent_size: int = 1500, child_size: int = 250):
        self.llm = llm
        self.parent_size = parent_size
        self.child_size = child_size
        self.parents: dict[str, Document] = {}
        self.children_store = build_vector_store([], embeddings)

    def ingest(self, docs: list[Document]) -> tuple[int, int]:
        parents = split_documents(docs, self.parent_size, 100)
        child_count = 0
        for parent in parents:
            pid = parent.metadata["chunk_id"]
            self.parents[pid] = parent
            children = split_documents([parent], self.child_size, 30)
            for child in children:
                child.metadata["parent_id"] = pid
            self.children_store.add_documents(children)
            child_count += len(children)
        return len(parents), child_count

    def retrieve(self, question: str, k: int = 3) -> list[Document]:
        hits = self.children_store.similarity_search(question, k=k * 4)
        ordered: list[str] = []
        for hit in hits:
            pid = hit.metadata["parent_id"]
            if pid not in ordered:
                ordered.append(pid)
        return [self.parents[pid] for pid in ordered[:k]]

    def ask(self, question: str, k: int = 3) -> RagAnswer:
        return generate_answer(self.llm, question, self.retrieve(question, k))

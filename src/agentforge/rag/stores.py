from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore, VectorStore

from agentforge.config import Settings, get_settings
from agentforge.errors import ConfigError


def build_vector_store(
    docs: list[Document],
    embeddings: Embeddings,
    settings: Settings | None = None,
    collection: str = "agentforge",
) -> VectorStore:
    s = settings or get_settings()
    if s.vector_store == "chroma":
        try:
            from langchain_chroma import Chroma
        except ImportError as exc:
            raise ConfigError("install the chroma extra: pip install 'agentforge[chroma]'") from exc
        store = Chroma(
            collection_name=collection,
            embedding_function=embeddings,
            persist_directory=str(s.chroma_dir),
        )
        if docs:
            ids = [d.metadata.get("chunk_id") or None for d in docs]
            store.add_documents(docs, ids=ids if all(ids) else None)
        return store

    memory = InMemoryVectorStore(embeddings)
    if docs:
        memory.add_documents(docs)
    return memory

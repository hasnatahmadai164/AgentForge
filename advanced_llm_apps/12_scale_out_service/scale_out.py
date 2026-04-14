"""A small knowledge service built so that every replica can share its state.
Answers are cached, chat history and vectors sit in Postgres, ingest runs as queued jobs.
With no REDIS_URL or DATABASE_URL set it falls back to in process stores, so it still runs on a laptop."""

import hashlib
import re
import threading
from dataclasses import dataclass, field
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from agentforge.log import get_logger
from agentforge.memory.window import window_messages
from agentforge.rag.answer import generate_answer
from agentforge.rag.splitters import split_documents
from agentforge.state.factory import Backends, build_backends
from agentforge.state.memory import MemoryDocStore

log = get_logger(__name__)

CHAT_SYSTEM = "You are a helpful assistant for a small knowledge base. Keep answers short."


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


@dataclass
class Answer:
    text: str
    sources: list[str] = field(default_factory=list)
    cached: bool = False


class ScaleOutService:
    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, backends: Backends | None = None, dim: int = 256):
        self.llm = llm
        self.embeddings = embeddings
        self.backends = backends or build_backends()
        make_store = self.backends.vector_store
        self.store: Any = make_store(embeddings, dim) if make_store else MemoryDocStore(embeddings)
        self._version_key = "kb:version"
        self._local_version = 0
        self._lock = threading.Lock()

    @property
    def kind(self) -> dict[str, str]:
        return self.backends.kind

    # the version is part of every cache key, so any ingest makes old answers unreachable on all replicas
    def _version(self) -> str:
        v = self.backends.cache.get(self._version_key)
        return str(v if v is not None else self._local_version)

    def _bump_version(self) -> None:
        with self._lock:
            self._local_version += 1
            current = self.backends.cache.get(self._version_key)
            self.backends.cache.set(self._version_key, int(current or 0) + 1)

    def ingest(self, source: str, text: str) -> int:
        """replaces whatever was stored for this source, so running the same job twice is safe"""
        chunks = split_documents([Document(page_content=text, metadata={"source": source})], chunk_size=600, overlap=80)
        self.store.delete_source(source)
        n = self.store.add_documents(chunks)
        self._bump_version()
        log.info("ingested %s chunks from %s", n, source)
        return n

    def enqueue_ingest(self, source: str, text: str) -> str:
        return self.backends.queue.push({"source": source, "text": text})

    def work_once(self) -> bool:
        """handles one job, returns False when the queue is empty"""
        job = self.backends.queue.pop()
        if job is None:
            return False
        try:
            self.ingest(job.payload["source"], job.payload["text"])
        except Exception as exc:
            log.warning("job %s failed: %s", job.id, type(exc).__name__)
            self.backends.queue.fail(job.id, f"{type(exc).__name__}: {exc}")
        else:
            self.backends.queue.ack(job.id)
        return True

    def drain(self, limit: int = 100) -> int:
        done = 0
        while done < limit and self.work_once():
            done += 1
        return done

    def ask(self, question: str, source: str | None = None, k: int = 4) -> Answer:
        key = hashlib.sha256(f"{self._version()}|{source}|{k}|{_norm(question)}".encode()).hexdigest()
        hit = self.backends.cache.get(key)
        if hit:
            return Answer(hit["text"], hit["sources"], cached=True)
        docs = self.store.similarity_search(question, k=k, source=source)
        rag = generate_answer(self.llm, question, docs)
        sources = sorted({str(d.metadata.get("source")) for d in rag.used_docs})
        self.backends.cache.set(key, {"text": rag.text, "sources": sources})
        return Answer(rag.text, sources)

    def chat(self, session_id: str, message: str, window: int = 10) -> str:
        history = self.backends.history(session_id)
        human = HumanMessage(content=message)
        past = window_messages(history.messages, window)
        reply = str(self.llm.invoke([SystemMessage(content=CHAT_SYSTEM), *past, human]).content)
        history.add_messages([human, AIMessage(content=reply)])
        return reply

    def stats(self) -> dict[str, Any]:
        return {"backends": self.kind, "chunks": self.store.count(), "queued": self.backends.queue.size()}

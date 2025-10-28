import itertools
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from agentforge.state.protocols import Job
from agentforge.utils.vectors import cosine


class MemoryJobQueue:
    """same behavior as the shared queues, but only for one process. good for tests and single worker setups"""

    def __init__(
        self, visibility_timeout: float = 30.0, max_attempts: int = 3, clock: Callable[[], float] = time.monotonic
    ):
        self.visibility_timeout = visibility_timeout
        self.max_attempts = max_attempts
        self.clock = clock
        self._ids = itertools.count(1)
        self._pending: deque[Job] = deque()
        self._inflight: dict[str, tuple[Job, float]] = {}
        self.dead: list[Job] = []
        self._lock = threading.Lock()

    def push(self, payload: dict[str, Any]) -> str:
        with self._lock:
            job = Job(str(next(self._ids)), dict(payload))
            self._pending.append(job)
            return job.id

    def _reap(self) -> None:
        now = self.clock()
        for jid, (job, deadline) in list(self._inflight.items()):
            if deadline <= now:
                del self._inflight[jid]
                self._retry_or_bury(job)

    def _retry_or_bury(self, job: Job) -> None:
        if job.attempts >= self.max_attempts:
            self.dead.append(job)
        else:
            self._pending.append(job)

    def pop(self) -> Job | None:
        with self._lock:
            self._reap()
            if not self._pending:
                return None
            job = self._pending.popleft()
            job.attempts += 1
            self._inflight[job.id] = (job, self.clock() + self.visibility_timeout)
            return job

    def ack(self, job_id: str) -> None:
        with self._lock:
            self._inflight.pop(job_id, None)

    def fail(self, job_id: str, error: str) -> None:
        with self._lock:
            entry = self._inflight.pop(job_id, None)
            if entry:
                entry[0].meta["last_error"] = error
                self._retry_or_bury(entry[0])

    def size(self) -> int:
        with self._lock:
            self._reap()
            return len(self._pending)

    def dead_jobs(self) -> list[Job]:
        return list(self.dead)


class MemoryDocStore:
    """same calls as PgVectorStore without a database, so a project runs on a laptop and in tests"""

    def __init__(self, embeddings: Embeddings):
        self.embeddings = embeddings
        self._rows: list[tuple[Document, list[float]]] = []
        self._lock = threading.Lock()

    def add_documents(self, docs: list[Document]) -> int:
        vectors = self.embeddings.embed_documents([d.page_content for d in docs]) if docs else []
        with self._lock:
            self._rows.extend(zip(docs, vectors, strict=True))
        return len(docs)

    def similarity_search(self, query: str, k: int = 4, source: str | None = None) -> list[Document]:
        q = self.embeddings.embed_query(query)
        with self._lock:
            rows = [r for r in self._rows if source is None or r[0].metadata.get("source") == source]
        ranked = sorted(rows, key=lambda r: cosine(q, r[1]), reverse=True)
        return [d for d, _ in ranked[:k]]

    def delete_source(self, source: str) -> int:
        with self._lock:
            before = len(self._rows)
            self._rows = [r for r in self._rows if r[0].metadata.get("source") != source]
            return before - len(self._rows)

    def count(self) -> int:
        return len(self._rows)

    def sources(self) -> list[str]:
        return sorted({str(d.metadata.get("source")) for d, _ in self._rows})

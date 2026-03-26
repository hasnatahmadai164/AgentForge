"""A gateway that answers repeated or near repeated questions from a cache.
Exact matches are free, close matches use embeddings, everything else goes to the model."""

import hashlib
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from agentforge.utils.vectors import cosine


@dataclass
class Entry:
    scope: str
    question: str
    vector: list[float]
    answer: str
    created: float
    hits: int = 0


@dataclass
class CacheStats:
    exact_hits: int = 0
    semantic_hits: int = 0
    misses: int = 0
    evictions: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.exact_hits + self.semantic_hits + self.misses
        return round((self.exact_hits + self.semantic_hits) / total, 3) if total else 0.0


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _scope(system: str) -> str:
    # answers depend on the system prompt, so it is part of the cache key
    return hashlib.sha256(system.encode()).hexdigest()[:16]


def _key(scope: str, question: str) -> str:
    return scope + ":" + hashlib.sha256(_norm(question).encode()).hexdigest()


@dataclass
class SemanticCache:
    embeddings: Embeddings
    threshold: float = 0.9
    ttl: float = 3600.0
    max_entries: int = 1000
    clock: Callable[[], float] = time.monotonic
    entries: dict[str, Entry] = field(default_factory=dict)
    stats: CacheStats = field(default_factory=CacheStats)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _expire(self) -> None:
        cutoff = self.clock() - self.ttl
        for k in [k for k, e in self.entries.items() if e.created < cutoff]:
            del self.entries[k]
            self.stats.evictions += 1

    def lookup(self, system: str, question: str) -> tuple[str, str] | None:
        """returns (answer, kind) where kind is exact or semantic"""
        scope = _scope(system)
        with self._lock:
            self._expire()
            hit = self.entries.get(_key(scope, question))
            if hit:
                hit.hits += 1
                self.stats.exact_hits += 1
                return hit.answer, "exact"
            candidates = [e for e in self.entries.values() if e.scope == scope]
        if not candidates:
            return None
        qv = self.embeddings.embed_query(question)
        best = max(candidates, key=lambda e: cosine(qv, e.vector))
        if cosine(qv, best.vector) >= self.threshold:
            with self._lock:
                best.hits += 1
                self.stats.semantic_hits += 1
            return best.answer, "semantic"
        return None

    def store(self, system: str, question: str, answer: str) -> None:
        scope = _scope(system)
        vec = self.embeddings.embed_query(question)
        with self._lock:
            if len(self.entries) >= self.max_entries:
                oldest = min(self.entries, key=lambda k: self.entries[k].created)
                del self.entries[oldest]
                self.stats.evictions += 1
            self.entries[_key(scope, question)] = Entry(scope, question, vec, answer, self.clock())

    def clear(self) -> int:
        with self._lock:
            n = len(self.entries)
            self.entries.clear()
            return n


@dataclass
class CachedGateway:
    llm: BaseChatModel
    cache: SemanticCache
    system: str = "You are a concise, helpful assistant."

    def ask(self, question: str, use_cache: bool = True) -> dict[str, object]:
        if use_cache:
            found = self.cache.lookup(self.system, question)
            if found:
                return {"answer": found[0], "cache": found[1]}
        with self.cache._lock:
            self.cache.stats.misses += 1
        reply = self.llm.invoke([SystemMessage(content=self.system), HumanMessage(content=question)])
        answer = str(reply.content)
        # never cache an empty reply, it would poison every similar question
        if answer.strip():
            self.cache.store(self.system, question, answer)
        return {"answer": answer, "cache": "miss"}

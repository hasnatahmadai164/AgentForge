"""Pick memory, Redis or Postgres from settings. With no urls set everything stays in process, like before."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.embeddings import Embeddings

from agentforge.config import Settings, get_settings
from agentforge.memory.history import SQLiteChatHistory
from agentforge.state.memory import MemoryJobQueue
from agentforge.state.protocols import JobQueue, RateLimiter


@dataclass
class Backends:
    cache: Any
    limiter: RateLimiter
    queue: JobQueue
    history: Callable[[str], BaseChatMessageHistory]
    vector_store: Callable[[Embeddings, int], Any] | None
    kind: dict[str, str]


def build_limiter(settings: Settings) -> RateLimiter:
    if settings.redis_url:
        from agentforge.state.redis_store import RedisRateLimiter, redis_client

        return RedisRateLimiter(redis_client(settings.redis_url.get_secret_value()), settings.rate_limit_per_minute)
    from agentforge.api.ratelimit import SlidingWindowLimiter

    return SlidingWindowLimiter(settings.rate_limit_per_minute)


def build_backends(settings: Settings | None = None, sqlite_path: str = "chat_history.db") -> Backends:
    s = settings or get_settings()
    kind = {"cache": "memory", "limiter": "memory", "queue": "memory", "history": "sqlite", "vectors": "none"}

    if s.redis_url:
        from agentforge.state.redis_store import RedisCache, RedisJobQueue, redis_client

        client = redis_client(s.redis_url.get_secret_value())
        cache: Any = RedisCache(client)
        queue: JobQueue = RedisJobQueue(client)
        kind.update(cache="redis", limiter="redis", queue="redis")
    else:
        from agentforge.cache import TTLCache

        cache, queue = TTLCache(), MemoryJobQueue()
    limiter = build_limiter(s)

    history: Callable[[str], BaseChatMessageHistory] = lambda sid: SQLiteChatHistory(sid, sqlite_path)  # noqa: E731
    vectors: Callable[[Embeddings, int], Any] | None = None
    if s.database_url:
        from agentforge.state.postgres_store import PgVectorStore, PostgresChatHistory

        url = s.database_url.get_secret_value()
        history = lambda sid: PostgresChatHistory(sid, url)  # noqa: E731
        vectors = lambda emb, dim: PgVectorStore(url, emb, dim)  # noqa: E731
        kind.update(history="postgres", vectors="pgvector")
        if not s.redis_url:
            from agentforge.state.postgres_store import PostgresJobQueue

            queue = PostgresJobQueue(url)
            kind["queue"] = "postgres"
    return Backends(cache, limiter, queue, history, vectors, kind)

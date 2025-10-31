import os
import uuid

import fakeredis
import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from agentforge.config import Settings
from agentforge.errors import RateLimitExceeded
from agentforge.llm.fake import HashEmbeddings
from agentforge.state.factory import build_backends
from agentforge.state.memory import MemoryJobQueue
from agentforge.state.redis_store import RedisCache, RedisJobQueue, RedisRateLimiter

REDIS_URL = os.environ.get("AGENTFORGE_TEST_REDIS_URL")
PG_URL = os.environ.get("AGENTFORGE_TEST_DATABASE_URL")


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def redis_client():
    if REDIS_URL:
        import redis

        client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
        client.flushdb()
        yield client
        client.flushdb()
    else:
        yield fakeredis.FakeStrictRedis(decode_responses=True)


@pytest.fixture
def pg_url():
    if not PG_URL:
        pytest.skip("set AGENTFORGE_TEST_DATABASE_URL to run the postgres tests")
    import psycopg

    suffix = uuid.uuid4().hex[:8]
    yield PG_URL, suffix
    with psycopg.connect(PG_URL, autocommit=True) as conn:
        for t in (f"chat_{suffix}", f"jobs_{suffix}", f"chunks_{suffix}"):
            conn.execute(f"drop table if exists {t}")


def queue_contract(make):
    clock = Clock()
    q = make(clock)
    first = q.push({"n": 1})
    q.push({"n": 2})
    assert q.size() == 2
    job = q.pop()
    assert job.id == first and job.payload == {"n": 1} and job.attempts == 1
    assert q.size() == 1
    q.ack(job.id)
    second = q.pop()
    assert second.payload == {"n": 2}
    q.fail(second.id, "boom")
    again = q.pop()
    assert again.id == second.id and again.attempts == 2
    q.fail(again.id, "boom")
    third = q.pop()
    assert third.attempts == 3
    q.fail(third.id, "boom")
    assert q.pop() is None
    assert [j.id for j in q.dead_jobs()] == [second.id]


def test_memory_queue_contract():
    queue_contract(lambda clock: MemoryJobQueue(clock=clock))


def test_memory_queue_gives_back_stalled_jobs():
    clock = Clock()
    q = MemoryJobQueue(visibility_timeout=10, clock=clock)
    q.push({"a": 1})
    assert q.pop() is not None
    assert q.pop() is None
    clock.now += 11
    again = q.pop()
    assert again is not None and again.attempts == 2


def test_redis_queue_contract(redis_client):
    queue_contract(lambda clock: RedisJobQueue(redis_client, clock=clock))


def test_redis_queue_gives_back_stalled_jobs(redis_client):
    clock = Clock()
    q = RedisJobQueue(redis_client, visibility_timeout=10, clock=clock)
    q.push({"a": 1})
    assert q.pop() is not None
    assert q.pop() is None
    clock.now += 11
    again = q.pop()
    assert again is not None and again.attempts == 2


def test_redis_queue_two_workers_never_share_a_job(redis_client):
    a, b = RedisJobQueue(redis_client), RedisJobQueue(redis_client)
    for i in range(6):
        a.push({"i": i})
    got = [q.pop().id for _ in range(3) for q in (a, b)]
    assert len(set(got)) == 6


def test_redis_cache_round_trip(redis_client):
    cache = RedisCache(redis_client, ttl=5)
    assert cache.get("k") is None
    cache.set("k", {"a": [1, 2]})
    assert cache.get("k") == {"a": [1, 2]}
    assert redis_client.ttl("af:cache:k") > 0
    cache.delete("k")
    assert cache.get("k") is None


def test_redis_limiter_blocks_and_recovers(redis_client):
    clock = Clock()
    lim = RedisRateLimiter(redis_client, limit=3, window=60, clock=clock)
    for _ in range(3):
        lim.check("a")
    with pytest.raises(RateLimitExceeded) as err:
        lim.check("a")
    assert 0 < err.value.retry_after <= 60
    lim.check("b")  # other keys are not affected
    clock.now += 61
    lim.check("a")


def test_redis_limiter_refused_calls_do_not_extend_the_block(redis_client):
    clock = Clock()
    lim = RedisRateLimiter(redis_client, limit=2, window=60, clock=clock)
    lim.check("a")
    lim.check("a")
    for _ in range(5):
        with pytest.raises(RateLimitExceeded):
            lim.check("a")
    assert redis_client.zcard("af:rl:a") == 2


def test_two_limiters_share_one_count(redis_client):
    one = RedisRateLimiter(redis_client, limit=2)
    two = RedisRateLimiter(redis_client, limit=2)
    one.check("k")
    two.check("k")
    with pytest.raises(RateLimitExceeded):
        one.check("k")


def test_factory_defaults_stay_in_process(tmp_path):
    b = build_backends(Settings(redis_url=None, database_url=None), sqlite_path=str(tmp_path / "h.db"))
    assert b.kind == {"cache": "memory", "limiter": "memory", "queue": "memory", "history": "sqlite", "vectors": "none"}
    b.history("s1").add_user_message("hi")
    assert b.history("s1").messages[0].content == "hi"


@pytest.mark.skipif(not REDIS_URL, reason="set AGENTFORGE_TEST_REDIS_URL")
def test_factory_with_redis_url():
    b = build_backends(Settings(redis_url=REDIS_URL))
    assert b.kind["cache"] == "redis" and b.kind["limiter"] == "redis" and b.kind["queue"] == "redis"


def test_create_app_uses_redis_limiter_when_configured(monkeypatch):
    from agentforge.api.app import create_app
    from agentforge.state import factory

    seen = []
    monkeypatch.setattr(factory, "redis_client", None, raising=False)
    import agentforge.state.redis_store as rs

    monkeypatch.setattr(
        rs, "redis_client", lambda url: seen.append(url) or fakeredis.FakeStrictRedis(decode_responses=True)
    )
    app = create_app("t", [], Settings(redis_url="redis://example:1/0"))
    assert seen == ["redis://example:1/0"]
    assert isinstance(app.state.limiter, rs.RedisRateLimiter)


def test_postgres_history_round_trip(pg_url):
    from agentforge.state.postgres_store import PostgresChatHistory

    url, sfx = pg_url
    h = PostgresChatHistory("s1", url, table=f"chat_{sfx}")
    other = PostgresChatHistory("s2", url, table=f"chat_{sfx}")
    h.add_messages([HumanMessage("hello"), AIMessage("hi there")])
    other.add_user_message("separate")
    assert [m.content for m in h.messages] == ["hello", "hi there"]
    assert isinstance(h.messages[1], AIMessage)
    h.clear()
    assert h.messages == [] and len(other.messages) == 1


def test_postgres_queue_contract(pg_url):
    from agentforge.state.postgres_store import PostgresJobQueue

    url, sfx = pg_url
    queue_contract(lambda clock: PostgresJobQueue(url, table=f"jobs_{sfx}"))


def test_postgres_queue_workers_never_share_a_job(pg_url):
    from agentforge.state.postgres_store import PostgresJobQueue

    url, sfx = pg_url
    a, b = PostgresJobQueue(url, table=f"jobs_{sfx}"), PostgresJobQueue(url, table=f"jobs_{sfx}")
    for i in range(6):
        a.push({"i": i})
    got = [q.pop().id for _ in range(3) for q in (a, b)]
    assert len(set(got)) == 6


def test_postgres_queue_expired_lock_comes_back(pg_url):
    from agentforge.state.postgres_store import PostgresJobQueue

    url, sfx = pg_url
    q = PostgresJobQueue(url, table=f"jobs_{sfx}", visibility_timeout=0.2)
    q.push({"x": 1})
    assert q.pop() is not None
    assert q.pop() is None
    import time

    time.sleep(0.4)
    again = q.pop()
    assert again is not None and again.attempts == 2


def test_pgvector_search_and_source_filter(pg_url):
    from agentforge.state.postgres_store import PgVectorStore

    url, sfx = pg_url
    emb = HashEmbeddings()
    store = PgVectorStore(url, emb, dim=len(emb.embed_query("x")), table=f"chunks_{sfx}")
    store.add_documents(
        [
            Document("cats purr and nap in the sun", metadata={"source": "pets.md"}),
            Document("rockets burn fuel to reach orbit", metadata={"source": "space.md"}),
            Document("dogs bark at the mail carrier", metadata={"source": "pets.md"}),
        ]
    )
    assert store.count() == 3
    top = store.similarity_search("rockets reach orbit", k=1)
    assert top[0].metadata["source"] == "space.md"
    only_pets = store.similarity_search("rockets reach orbit", k=5, source="pets.md")
    assert {d.metadata["source"] for d in only_pets} == {"pets.md"}
    assert store.delete_source("pets.md") == 2
    assert store.count() == 1
    assert store.as_retriever(k=1).invoke("orbit")[0].metadata["source"] == "space.md"


def test_table_names_are_checked():
    from agentforge.state.postgres_store import _ident

    with pytest.raises(ValueError):
        _ident("x; drop table users")

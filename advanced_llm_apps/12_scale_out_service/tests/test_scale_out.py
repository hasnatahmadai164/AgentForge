import os

import fakeredis
import pytest
from fastapi.testclient import TestClient
from scale_out import ScaleOutService
from scale_out_api import app, get_service

from agentforge.config import Settings
from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.state.factory import Backends, build_backends
from agentforge.state.memory import MemoryJobQueue
from agentforge.state.redis_store import RedisCache, RedisJobQueue

DOC = "The ferry leaves at nine. Tickets cost twelve euros. Dogs travel free on the lower deck."


def local(tmp_path, replies=("an answer [1]",)):
    b = build_backends(Settings(redis_url=None, database_url=None), sqlite_path=str(tmp_path / "h.db"))
    return ScaleOutService(FakeChatModel.scripted(list(replies)), HashEmbeddings(), b)


def shared(client, tmp_path, llm):
    """two services over one redis, like two replicas behind a load balancer"""
    base = build_backends(Settings(redis_url=None, database_url=None), sqlite_path=str(tmp_path / "h.db"))
    b = Backends(RedisCache(client), base.limiter, RedisJobQueue(client), base.history, None, base.kind)
    return ScaleOutService(llm, HashEmbeddings(), b)


def test_ingest_and_ask_with_sources(tmp_path):
    svc = local(tmp_path)
    svc.ingest("ferry.md", DOC)
    out = svc.ask("when does the ferry leave?")
    assert out.sources == ["ferry.md"] and not out.cached


def test_second_identical_question_is_served_from_cache(tmp_path):
    svc = local(tmp_path)
    svc.ingest("ferry.md", DOC)
    svc.ask("When does the ferry leave?")
    again = svc.ask("  when does the FERRY leave? ")
    assert again.cached and len(svc.llm.calls) == 1


def test_ingest_clears_old_answers(tmp_path):
    svc = local(tmp_path, ["old [1]", "new [1]"])
    svc.ingest("ferry.md", DOC)
    assert svc.ask("when does the ferry leave?").text == "old [1]"
    svc.ingest("ferry.md", DOC.replace("nine", "ten"))
    out = svc.ask("when does the ferry leave?")
    assert not out.cached and out.text == "new [1]"


def test_reingesting_a_source_does_not_duplicate(tmp_path):
    svc = local(tmp_path)
    svc.ingest("ferry.md", DOC)
    first = svc.store.count()
    svc.ingest("ferry.md", DOC)
    assert svc.store.count() == first


def test_nothing_indexed_means_no_model_call(tmp_path):
    svc = local(tmp_path)
    out = svc.ask("anything?")
    assert "could not find" in out.text and svc.llm.calls == []


def test_jobs_are_worked_off_the_queue(tmp_path):
    svc = local(tmp_path)
    svc.enqueue_ingest("a.md", DOC)
    svc.enqueue_ingest("b.md", "Trains run every hour.")
    assert svc.stats()["queued"] == 2
    assert svc.drain() == 2
    assert svc.store.sources() == ["a.md", "b.md"]


def test_failed_job_is_retried_then_parked(tmp_path):
    svc = local(tmp_path)
    svc.backends.queue = MemoryJobQueue(max_attempts=2)
    svc.enqueue_ingest("bad.md", "text")
    svc.store.add_documents = lambda docs: (_ for _ in ()).throw(RuntimeError("db down"))
    assert svc.drain() == 2
    dead = svc.backends.queue.dead_jobs()
    assert len(dead) == 1 and "db down" in dead[0].meta["last_error"]


def test_chat_keeps_history_per_session(tmp_path):
    svc = local(tmp_path, ["hi", "again"])
    svc.chat("s1", "hello")
    svc.chat("s1", "and now?")
    assert len(svc.backends.history("s1").messages) == 4
    assert svc.backends.history("s2").messages == []
    # the second call saw the first exchange
    assert len(svc.llm.calls[1]) == 4


def test_cache_and_queue_are_shared_between_replicas(tmp_path):
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    llm_a, llm_b = FakeChatModel.scripted(["from a [1]"]), FakeChatModel.scripted(["from b [1]"])
    a, b = shared(client, tmp_path, llm_a), shared(client, tmp_path, llm_b)
    a.enqueue_ingest("ferry.md", DOC)
    assert b.work_once() and not a.work_once()
    # replica b indexed the doc into its own store, so only b can answer. the cache entry is shared though
    out_b = b.ask("when does the ferry leave?")
    out_a = a.ask("when does the ferry leave?")
    assert out_b.text == "from b [1]" and out_a.cached and out_a.text == "from b [1]"
    assert llm_a.calls == []


def test_api_flow(tmp_path):
    svc = local(tmp_path, ["The ferry leaves at nine [1]", "chat reply"])
    app.dependency_overrides[get_service] = lambda: svc
    client = TestClient(app)
    r = client.post("/scale/documents", json={"source": "ferry.md", "text": DOC})
    assert r.status_code == 202
    assert svc.drain() == 1
    body = client.post("/scale/ask", json={"question": "when does the ferry leave?"}).json()
    assert body["sources"] == ["ferry.md"] and body["cached"] is False
    assert client.post("/scale/ask", json={"question": "when does the ferry leave?"}).json()["cached"] is True
    assert client.post("/scale/chat/abc", json={"message": "hi"}).json() == {"reply": "chat reply"}
    stats = client.get("/scale/stats").json()
    assert stats["chunks"] >= 1 and stats["backends"]["queue"] == "memory"
    assert client.post("/scale/ask", json={"question": ""}).status_code == 422
    app.dependency_overrides.clear()


REDIS_URL = os.environ.get("AGENTFORGE_TEST_REDIS_URL")
PG_URL = os.environ.get("AGENTFORGE_TEST_DATABASE_URL")


@pytest.mark.skipif(not (REDIS_URL and PG_URL), reason="set AGENTFORGE_TEST_REDIS_URL and AGENTFORGE_TEST_DATABASE_URL")
def test_against_real_redis_and_postgres():
    import psycopg
    import redis

    redis.Redis.from_url(REDIS_URL).flushdb()
    with psycopg.connect(PG_URL, autocommit=True) as conn:
        conn.execute("drop table if exists doc_chunks")
        conn.execute("drop table if exists chat_messages")
    b = build_backends(Settings(redis_url=REDIS_URL, database_url=PG_URL))
    assert b.kind == {
        "cache": "redis",
        "limiter": "redis",
        "queue": "redis",
        "history": "postgres",
        "vectors": "pgvector",
    }
    llm = FakeChatModel.scripted(["The ferry leaves at nine [1]", "hello"])
    svc = ScaleOutService(llm, HashEmbeddings(), b)
    svc.enqueue_ingest("ferry.md", DOC)
    assert svc.drain() == 1
    first = svc.ask("when does the ferry leave?")
    assert first.sources == ["ferry.md"]
    # a second replica with its own service object sees the same cache, vectors and history
    other = ScaleOutService(
        FakeChatModel.scripted(["unused"]),
        HashEmbeddings(),
        build_backends(Settings(redis_url=REDIS_URL, database_url=PG_URL)),
    )
    assert other.ask("when does the ferry leave?").cached
    assert other.store.count() == svc.store.count() >= 1
    svc.chat("s1", "hi")
    assert len(other.backends.history("s1").messages) == 2

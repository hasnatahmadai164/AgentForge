import asyncio

from fastapi.testclient import TestClient
from queue_worker import JobStore, Worker, summarize_handler
from queue_worker_api import app, get_store

from agentforge.llm.fake import FakeChatModel


def test_claim_respects_run_at_and_order():
    store = JobStore()
    late = store.enqueue("k", {}, delay=100, now=0)
    first = store.enqueue("k", {"n": 1}, now=0)
    second = store.enqueue("k", {"n": 2}, now=0)
    assert store.claim(now=1).id == first
    assert store.claim(now=1).id == second
    assert store.claim(now=1) is None
    assert store.claim(now=200).id == late


def test_failure_backs_off_then_goes_dead():
    store = JobStore()
    store.enqueue("k", {}, max_attempts=2, now=0)
    job = store.claim(now=0)
    assert store.fail(job, "boom", now=0, base_delay=10) == "retry"
    assert store.claim(now=5) is None  # still waiting out the delay
    job = store.claim(now=10)
    assert job.attempts == 2
    assert store.fail(job, "boom again", now=10) == "dead"
    assert store.get(job.id).status == "dead" and store.get(job.id).error == "boom again"


def test_recover_stuck_and_requeue_dead():
    store = JobStore()
    store.enqueue("k", {}, now=0)
    store.claim(now=0)
    assert store.recover_stuck(older_than=60, now=30) == 0
    assert store.recover_stuck(older_than=60, now=100) == 1
    job = store.claim(now=100)
    store.fail(job, "x", now=100)
    store.conn.execute("update jobs set status='dead' where id=?", (job.id,))
    assert store.requeue_dead(job.id) and not store.requeue_dead(job.id)


async def test_worker_runs_handlers_and_stores_results():
    store = JobStore()

    async def double(payload):
        return payload["n"] * 2

    worker = Worker(store, {"double": double}, concurrency=2, poll=0.01)
    ids = [store.enqueue("double", {"n": n}) for n in (1, 2, 3)]
    worker.start()
    for _ in range(100):
        if all(store.get(i).status == "done" for i in ids):
            break
        await asyncio.sleep(0.01)
    await worker.stop()
    assert [store.get(i).result for i in ids] == ["2", "4", "6"]


async def test_failing_job_retries_then_dies_and_unknown_kind_is_a_failure():
    store = JobStore()
    calls = []

    async def flaky(payload):
        calls.append(1)
        raise RuntimeError("nope")

    worker = Worker(store, {"flaky": flaky}, base_delay=0)
    flaky_id = store.enqueue("flaky", {}, max_attempts=3)
    ghost_id = store.enqueue("ghost", {}, max_attempts=1)
    for _ in range(10):
        await worker.process_one()
    assert len(calls) == 3
    assert store.get(flaky_id).status == "dead" and "RuntimeError" in store.get(flaky_id).error
    assert store.get(ghost_id).status == "dead" and "no handler" in store.get(ghost_id).error


async def test_stop_waits_for_running_job():
    store = JobStore()
    finished = []

    async def slow(payload):
        await asyncio.sleep(0.1)
        finished.append(1)

    worker = Worker(store, {"slow": slow}, concurrency=1, poll=0.01)
    store.enqueue("slow", {})
    worker.start()
    await asyncio.sleep(0.03)
    await worker.stop(grace=2)
    assert finished == [1]


async def test_llm_handler():
    handler = summarize_handler(FakeChatModel.scripted(["short version"]))
    assert await handler({"text": "long text"}) == "short version"


def test_api_enqueue_and_inspect():
    store = JobStore()
    app.dependency_overrides[get_store] = lambda: store
    client = TestClient(app)
    job_id = client.post("/jobs", json={"text": "hello world"}).json()["job_id"]
    assert client.get(f"/jobs/{job_id}").json()["status"] == "pending"
    assert client.get("/jobs/999").status_code == 404
    assert client.get("/jobs/dead").json() == []
    app.dependency_overrides.clear()

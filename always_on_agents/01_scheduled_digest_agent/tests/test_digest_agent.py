import asyncio
import json

import pytest
from digest_agent import DigestAgent, MemoryBuffer, file_sink
from digest_agent_api import app, get_agent, get_buffer
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel


def make(source, sinks, replies=("the digest",), **kw):
    return DigestAgent(FakeChatModel.scripted(list(replies)), source, sinks, jitter=0, **kw)


async def test_run_once_delivers_to_every_sink():
    got = []

    async def src():
        return ["a", "b"]

    async def sink1(d):
        got.append(("one", d))

    async def sink2(d):
        got.append(("two", d))

    agent = make(src, [sink1, sink2])
    assert await agent.run_once() == "the digest"
    assert got == [("one", "the digest"), ("two", "the digest")]
    assert agent.stats.runs == 1 and agent.stats.failures == 0


async def test_no_items_means_no_model_call():
    async def src():
        return []

    agent = make(src, [])
    assert await agent.run_once() is None
    assert agent.llm.calls == []


async def test_failures_are_counted_and_back_off():
    async def src():
        raise ConnectionError("feed down")

    agent = make(src, [], interval=3600)
    for _ in range(3):
        assert await agent.run_once() is None
    assert agent.stats.consecutive_failures == 3 and "feed down" in agent.stats.last_error
    assert agent.next_delay() == 20  # 5 * 2**2, far below the normal interval


async def test_recovery_resets_backoff():
    state = {"fail": True}

    async def src():
        if state["fail"]:
            raise RuntimeError("x")
        return ["item"]

    agent = make(src, [])
    await agent.run_once()
    state["fail"] = False
    assert await agent.run_once() == "the digest"
    assert agent.stats.consecutive_failures == 0
    assert agent.next_delay() == agent.interval


async def test_overlapping_runs_are_skipped():
    gate = asyncio.Event()

    async def slow_src():
        await gate.wait()
        return ["x"]

    agent = make(slow_src, [])
    first = asyncio.create_task(agent.run_once())
    await asyncio.sleep(0)
    assert await agent.run_once() is None
    assert agent.stats.skipped_overlap == 1
    gate.set()
    await first


async def test_run_forever_uses_injected_sleeper_and_stops():
    sleeps = []
    buf = MemoryBuffer(["x"])

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        agent.stop()

    agent = make(buf.drain, [], sleeper=fake_sleep, interval=60)
    await agent.run_forever()
    assert sleeps == [60] and agent.stats.runs == 1


async def test_file_sink_appends_json_lines(tmp_path):
    sink = file_sink(tmp_path / "out.jsonl")
    await sink("first")
    await sink("second")
    lines = (tmp_path / "out.jsonl").read_text().splitlines()
    assert [json.loads(line)["digest"] for line in lines] == ["first", "second"]


@pytest.mark.parametrize("jitter", [0.0, 0.2])
def test_jitter_stays_in_bounds(jitter):
    agent = DigestAgent(FakeChatModel.scripted(["x"]), MemoryBuffer().drain, [], interval=100, jitter=jitter)
    for _ in range(50):
        assert 100 * (1 - jitter) <= agent.next_delay() <= 100 * (1 + jitter)


def test_api_push_and_run_now(tmp_path):
    buf = MemoryBuffer()
    agent = DigestAgent(
        FakeChatModel.scripted(["api digest"]), buf.drain, [file_sink(tmp_path / "d.jsonl")], interval=999
    )
    app.dependency_overrides[get_buffer] = lambda: buf
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    assert client.post("/digest/items", json={"items": ["one", "two"]}).json() == {"queued": 2}
    assert client.post("/digest/run-now").json() == {"digest": "api digest"}
    assert client.get("/digest/stats").json()["runs"] == 1
    app.dependency_overrides.clear()

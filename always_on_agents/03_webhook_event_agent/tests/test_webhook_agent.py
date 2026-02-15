import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from webhook_agent import Event, IdempotencyCache, WebhookAgent, parse_event, sign, verify_signature
from webhook_agent_api import app, get_agent

from agentforge.llm.fake import FakeChatModel

SECRET = "whsec"
ISSUE = {"action": "opened", "issue": {"title": "Crash on start", "body": "stack trace ..."}}
REPLY = json.dumps({"labels": ["bug"], "priority": "high", "reply": "thanks, looking now"})


def test_signature_roundtrip_and_tamper_detection():
    body = b'{"a": 1}'
    good = sign(SECRET, body)
    assert verify_signature(SECRET, body, good)
    assert not verify_signature(SECRET, body + b" ", good)
    assert not verify_signature("other", body, good)
    assert not verify_signature(SECRET, body, None)


def test_idempotency_cache_evicts_oldest():
    cache = IdempotencyCache(size=2)
    assert cache.first_time("a") and cache.first_time("b")
    assert not cache.first_time("a")
    assert cache.first_time("c")  # evicts b
    assert cache.first_time("b")


def test_parse_event_builds_kind_from_header_and_action():
    ev = parse_event({"x-event-type": "issues", "x-delivery-id": "d1"}, json.dumps(ISSUE).encode())
    assert ev.kind == "issues.opened" and ev.id == "d1"


async def test_agent_processes_events_in_background():
    agent = WebhookAgent(FakeChatModel.scripted([REPLY]), workers=2)
    agent.start()
    assert agent.submit(Event("e1", "issues.opened", ISSUE))
    assert not agent.submit(Event("e1", "issues.opened", ISSUE))
    await agent.drain()
    assert agent.outcomes["e1"].status == "done" and agent.outcomes["e1"].detail["priority"] == "high"
    await agent.stop()


async def test_unknown_event_is_ignored_and_bad_model_output_fails_safely():
    agent = WebhookAgent(FakeChatModel.scripted(["not json"]), workers=1)
    agent.start()
    agent.submit(Event("a", "push", {}))
    agent.submit(Event("b", "issues.opened", ISSUE))
    await agent.drain()
    assert agent.outcomes["a"].status == "ignored"
    assert agent.outcomes["b"].status == "failed"
    await agent.stop()


async def test_full_queue_raises():
    agent = WebhookAgent(FakeChatModel.scripted([REPLY]), workers=0, queue_size=1)
    agent.submit(Event("1", "x", {}))
    with pytest.raises(asyncio.QueueFull):
        agent.submit(Event("2", "x", {}))


def test_http_flow(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    agent = WebhookAgent(FakeChatModel.scripted([REPLY]), workers=1)
    app.dependency_overrides[get_agent] = lambda: agent
    body = json.dumps(ISSUE).encode()
    headers = {"x-event-type": "issues", "x-delivery-id": "del-1", "x-signature": sign(SECRET, body)}
    with TestClient(app) as client:
        assert (
            client.post("/webhooks/events", content=body, headers={**headers, "x-signature": "sha256=bad"}).status_code
            == 401
        )
        first = client.post("/webhooks/events", content=body, headers=headers)
        assert first.status_code == 202 and first.json()["accepted"]
        again = client.post("/webhooks/events", content=body, headers=headers)
        assert again.json()["duplicate"] is True
        assert client.get("/webhooks/events/nope").status_code == 404
    app.dependency_overrides.clear()


def test_missing_secret_is_a_503(monkeypatch):
    monkeypatch.delenv("WEBHOOK_SECRET", raising=False)
    with TestClient(app) as client:
        assert client.post("/webhooks/events", content=b"{}").status_code == 503

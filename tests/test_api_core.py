import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.ratelimit import SlidingWindowLimiter
from agentforge.api.routes.chat import router as chat_router
from agentforge.config import Settings, get_settings
from agentforge.errors import GuardrailViolation, RateLimitExceeded
from agentforge.llm.fake import FakeChatModel


def make_client(**overrides):
    settings = Settings(_env_file=None, provider="fake", **overrides)
    boom = APIRouter()

    @boom.get("/boom")
    def _boom():
        raise RuntimeError("secret internals")

    @boom.get("/blocked")
    def _blocked():
        raise GuardrailViolation("no", ["reason one"])

    app = create_app("test", [chat_router, boom], settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_llm] = lambda: FakeChatModel.scripted(["pong"])
    return TestClient(app, raise_server_exceptions=False)


def test_health_endpoints_are_open():
    client = make_client(api_keys="k1")
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").status_code == 200


def test_chat_roundtrip_and_request_id():
    client = make_client()
    res = client.post("/v1/chat", json={"message": "ping"}, headers={"x-request-id": "abc"})
    assert res.json()["answer"] == "pong"
    assert res.headers["x-request-id"] == "abc"


def test_validation_error_on_empty_message():
    assert make_client().post("/v1/chat", json={"message": ""}).status_code == 422


def test_api_key_required_when_configured():
    client = make_client(api_keys="secret")
    assert client.post("/v1/chat", json={"message": "x"}).status_code == 401
    ok = client.post("/v1/chat", json={"message": "x"}, headers={"x-api-key": "secret"})
    assert ok.status_code == 200


def test_unhandled_errors_do_not_leak():
    res = make_client().get("/boom")
    assert res.status_code == 500
    assert "secret internals" not in res.text


def test_guardrail_error_maps_to_422():
    res = make_client().get("/blocked")
    assert res.status_code == 422
    assert res.json()["detail"] == ["reason one"]


def test_rate_limit_returns_429():
    client = make_client(rate_limit_per_minute=2)
    for _ in range(2):
        assert client.post("/v1/chat", json={"message": "x"}).status_code == 200
    res = client.post("/v1/chat", json={"message": "x"})
    assert res.status_code == 429
    assert "retry-after" in res.headers


def test_stream_endpoint_emits_done():
    res = make_client().post("/v1/chat/stream", json={"message": "x"})
    assert "event: done" in res.text


def test_oversized_body_rejected():
    client = make_client(max_request_bytes=50)
    res = client.post("/v1/chat", json={"message": "x" * 200})
    assert res.status_code == 413


def test_sliding_window_expires():
    now = {"t": 0.0}
    limiter = SlidingWindowLimiter(2, window=10, clock=lambda: now["t"])
    limiter.check("a")
    limiter.check("a")
    with pytest.raises(RateLimitExceeded):
        limiter.check("a")
    limiter.check("b")
    now["t"] = 11
    limiter.check("a")


def test_extra_lifespans_start_and_stop_with_app():
    from contextlib import asynccontextmanager

    events = []

    @asynccontextmanager
    async def worker(app):
        events.append("start")
        yield
        events.append("stop")

    settings = Settings(_env_file=None, provider="fake")
    with TestClient(create_app("t", [], settings, lifespans=[worker])) as client:
        assert client.get("/healthz").status_code == 200
        assert events == ["start"]
    assert events == ["start", "stop"]

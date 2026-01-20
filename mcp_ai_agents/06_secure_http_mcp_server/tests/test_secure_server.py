import pytest
from fastapi.testclient import TestClient
from mcp.types import LATEST_PROTOCOL_VERSION
from secure_server import build_server, create_asgi_app

from agentforge.config import Settings

HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": LATEST_PROTOCOL_VERSION,
        "capabilities": {},
        "clientInfo": {"name": "t", "version": "1"},
    },
}


def client(keys="s3cret"):
    settings = Settings(_env_file=None, provider="fake", api_keys=keys)
    return TestClient(create_asgi_app(settings, allowed_hosts=["testserver"]))


async def test_tools_do_their_job():
    mcp = build_server()
    _, stats = await mcp.call_tool("text_stats", {"text": "one two\nthree"})
    assert stats == {"characters": 13, "words": 3, "lines": 2}
    slug = await mcp.call_tool("slugify", {"text": "  Hello, MCP World!! "})
    assert slug[1]["result"] == "hello-mcp-world"


def test_health_is_open_but_mcp_needs_a_key():
    with client() as c:
        assert c.get("/healthz").json() == {"status": "ok"}
        assert c.post("/mcp", json=INIT, headers=HEADERS).status_code == 401
        wrong = c.post("/mcp", json=INIT, headers={**HEADERS, "x-api-key": "nope"})
        assert wrong.status_code == 401


def test_valid_key_can_initialize_and_call_a_tool():
    auth = {**HEADERS, "x-api-key": "s3cret"}
    with client() as c:
        init = c.post("/mcp", json=INIT, headers=auth)
        assert init.status_code == 200
        assert init.json()["result"]["serverInfo"]["name"] == "text-tools"
        call = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "slugify", "arguments": {"text": "A B"}},
        }
        res = c.post("/mcp", json=call, headers=auth)
        assert "a-b" in res.text


def test_no_keys_configured_means_open():
    with client(keys="") as c:
        assert c.post("/mcp", json=INIT, headers=HEADERS).status_code == 200


@pytest.mark.parametrize("keys", ["a,b", " a , b "])
def test_multiple_keys_accepted(keys):
    with client(keys) as c:
        assert c.post("/mcp", json=INIT, headers={**HEADERS, "x-api-key": "b"}).status_code == 200


def test_unknown_host_header_is_refused():
    app = create_asgi_app(Settings(_env_file=None, provider="fake", api_keys=""), allowed_hosts=["only.example.com"])
    with TestClient(app) as c:
        res = c.post("/mcp", json=INIT, headers=HEADERS)
        assert res.status_code in (400, 421)

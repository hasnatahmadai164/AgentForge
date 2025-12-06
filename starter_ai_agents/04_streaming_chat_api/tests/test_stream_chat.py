import json

from fastapi.testclient import TestClient
from stream_chat import StreamChat
from stream_chat_api import app, get_streamer

from agentforge.llm.fake import FakeChatModel


def parse_sse(raw: str):
    events = []
    for block in raw.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def test_tokens_arrive_in_order_then_done():
    chat = StreamChat(FakeChatModel.scripted(["streaming works nicely"]))
    events = [e async for e in chat.events("hi")]
    tokens = [e["data"]["text"] for e in events if e["event"] == "token"]
    assert "".join(tokens) == "streaming works nicely"
    assert len(tokens) == 3
    assert events[-1]["event"] == "done"
    assert events[-1]["data"]["output_tokens"] > 0


async def test_stops_when_client_disconnects():
    chat = StreamChat(FakeChatModel.scripted(["a b c d e f"]))

    async def gone() -> bool:
        return True

    chunks = [c async for c in chat.sse_stream("hi", gone)]
    assert chunks == []


def test_http_endpoint_streams_sse():
    app.dependency_overrides[get_streamer] = lambda: StreamChat(FakeChatModel.scripted(["one two"]))
    res = TestClient(app).post("/stream", json={"message": "x"})
    assert res.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(res.text)
    assert events[0][0] == "token" and events[-1][0] == "done"
    app.dependency_overrides.clear()

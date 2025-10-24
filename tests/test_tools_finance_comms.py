import base64
import json
import smtplib

import httpx
import pytest

from agentforge.tools.comms import send_email_tool, smtp_from_env, zoom_access_token, zoom_meeting_tool
from agentforge.tools.finance import finance_tools
from agentforge.tools.http import ToolHttp
from agentforge.tools.media import dalle_image_tool
from agentforge.tools.reasoning import Notebook, reasoning_tools


def http_with(handler):
    calls = []

    def wrapped(request):
        calls.append(request)
        return handler(request)

    return ToolHttp(httpx.Client(transport=httpx.MockTransport(wrapped))), calls


class FakeTicker:
    def __init__(self, info=None, hist=None):
        self.info = info or {}
        self._hist = hist

    def history(self, period):
        return self._hist


def test_stock_quote_formats_numbers():
    info = {"shortName": "Acme", "currentPrice": 12.5, "currency": "USD", "marketCap": 1234567, "trailingPE": 20.123}
    quote, _ = finance_tools(lambda s: FakeTicker(info))
    out = quote.invoke({"symbol": "acme"})
    assert (
        out.startswith("ACME") and "price: 12.50" in out and "market cap: 1,234,567" in out and "pe ratio: 20.12" in out
    )


def test_stock_quote_missing_and_invalid():
    quote, hist = finance_tools(lambda s: FakeTicker({}))
    assert quote.invoke({"symbol": "NOPE"}) == "no price data found for NOPE"
    assert "does not look like a ticker" in quote.invoke({"symbol": "a b; drop"})
    assert "period must be one of" in hist.invoke({"symbol": "AAPL", "period": "forever"})


def test_provider_errors_are_contained():
    class Broken:
        @property
        def info(self):
            raise RuntimeError("yahoo said no")

    out = finance_tools(lambda s: Broken())[0].invoke({"symbol": "AAPL"})
    assert out == "error: could not load AAPL: RuntimeError"


def test_stock_history_summary():
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame({"Close": [100.0, 110.0, 90.0, 120.0]})
    _, hist = finance_tools(lambda s: FakeTicker(hist=frame))
    out = hist.invoke({"symbol": "AAPL", "period": "1mo"})
    assert "4 trading days" in out and "change +20.00%" in out and "high 120.00, low 90.00" in out


class FakeSmtp:
    sent = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def send_message(self, msg):
        FakeSmtp.sent.append(msg)


def test_email_is_dry_run_by_default():
    FakeSmtp.sent.clear()
    tool = send_email_tool("me@x.test", FakeSmtp)
    out = tool.invoke({"to": "a@b.test", "subject": "hi", "body": "text"})
    assert out.startswith("dry run") and FakeSmtp.sent == []


def test_email_really_sends_only_to_allowed_recipients():
    FakeSmtp.sent.clear()
    tool = send_email_tool("me@x.test", FakeSmtp, allowed_recipients={"team.test"}, dry_run=False)
    assert tool.invoke({"to": "lee@team.test", "subject": "s", "body": "b"}) == "email sent to lee@team.test"
    assert FakeSmtp.sent[0]["To"] == "lee@team.test"
    assert "not on the allowed" in tool.invoke({"to": "x@other.test", "subject": "s", "body": "b"})
    assert len(FakeSmtp.sent) == 1


def test_email_blocks_header_injection_and_open_sending():
    tool = send_email_tool("me@x.test", FakeSmtp, allowed_recipients={"team.test"}, dry_run=False)
    assert "invalid" in tool.invoke({"to": "a@team.test", "subject": "hi\nBcc: x@evil.test", "body": "b"})
    assert "invalid" in tool.invoke({"to": "a@team.test\nbcc: x@y.z", "subject": "s", "body": "b"})
    open_tool = send_email_tool("me@x.test", FakeSmtp, dry_run=False)
    assert "needs an allowed recipients list" in open_tool.invoke({"to": "a@b.test", "subject": "s", "body": "b"})


def test_smtp_failures_are_reported():
    class Down(FakeSmtp):
        def send_message(self, msg):
            raise smtplib.SMTPServerDisconnected("gone")

    tool = send_email_tool("me@x.test", Down, allowed_recipients={"b.test"}, dry_run=False)
    assert tool.invoke({"to": "a@b.test", "subject": "s", "body": "b"}) == "error: smtp failed: SMTPServerDisconnected"


def test_smtp_env_check():
    from agentforge.errors import ToolExecutionError

    with pytest.raises(ToolExecutionError, match="SMTP_HOST"):
        smtp_from_env({})


def test_zoom_token_and_meeting():
    def handler(request):
        if request.url.host == "zoom.us":
            assert request.headers["authorization"].startswith("Basic ")
            return httpx.Response(200, json={"access_token": "tok"})
        assert request.headers["authorization"] == "Bearer tok"
        assert json.loads(request.content)["duration"] == 45
        return httpx.Response(201, json={"id": 99, "join_url": "https://zoom.test/j/99", "password": "pw"})

    http, calls = http_with(handler)
    token = zoom_access_token("acct", "cid", "secret", http)
    out = zoom_meeting_tool(token, http).invoke({"topic": "Sync", "start_time": "start-value", "duration_minutes": 45})
    assert "https://zoom.test/j/99" in out and "passcode: pw" in out
    assert (
        zoom_meeting_tool("t", http)
        .invoke({"topic": "x", "start_time": "s", "duration_minutes": 1})
        .startswith("error: duration")
    )


def test_image_url_and_b64(tmp_path):
    http, calls = http_with(lambda r: httpx.Response(200, json={"data": [{"url": "https://img.test/a.png"}]}))
    tool = dalle_image_tool("k", http, out_dir=tmp_path)
    assert "https://img.test/a.png" in tool.invoke({"prompt": "a cat", "size": "123x9"})
    assert json.loads(calls[0].content)["size"] == "1024x1024"
    http2, _ = http_with(
        lambda r: httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(b"PNGDATA").decode()}]})
    )
    out = dalle_image_tool("k", http2, out_dir=tmp_path).invoke({"prompt": "a dog"})
    assert out.startswith("image saved to") and (tmp_path / out.split("/")[-1]).read_bytes() == b"PNGDATA"


def test_reasoning_notebook_has_a_step_cap():
    book = Notebook(max_steps=2)
    think, analyze = reasoning_tools(book)
    assert think.invoke({"title": "plan", "thought": "split it", "confidence": 3}) == "step 1 noted (1 left)"
    assert analyze.invoke(
        {"title": "check", "result": "ok", "analysis": "fine", "next_action": "final_answer"}
    ).startswith("step 2")
    assert "final answer now" in think.invoke({"title": "more", "thought": "again"})
    assert book.steps[0]["extra"] == "confidence 1.00" and len(book.steps) == 2

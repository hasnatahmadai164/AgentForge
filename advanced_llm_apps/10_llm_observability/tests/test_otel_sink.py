import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from llm_observability import SpanStore, Tracer
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode
from otel_sink import OtelSink, langfuse_headers, otlp_exporter, parse_headers

from agentforge.errors import ConfigError
from agentforge.llm.fake import FakeChatModel


class Ticker:
    def __init__(self):
        self.t = 50.0

    def __call__(self):
        self.t += 0.25
        return self.t


def setup():
    store, mem = SpanStore(), InMemorySpanExporter()
    clock = Ticker()
    tracer = Tracer(store, clock=clock)
    sink = OtelSink(mem, store, batch=False, clock=clock)
    return tracer, sink, mem


def test_nested_spans_keep_their_parent_links():
    tracer, _, mem = setup()
    with tracer.span("request"), tracer.span("retrieve"), tracer.span("answer", kind="llm", model="gpt-4o-mini"):
        pass
    spans = {s.name: s for s in mem.get_finished_spans()}
    assert set(spans) == {"request", "retrieve", "answer"}
    assert spans["retrieve"].parent.span_id == spans["request"].context.span_id
    assert spans["answer"].parent.span_id == spans["retrieve"].context.span_id
    assert len({s.context.trace_id for s in spans.values()}) == 1
    assert spans["request"].parent is None


def test_llm_spans_carry_gen_ai_attributes():
    tracer, _, mem = setup()
    llm = FakeChatModel.scripted(["hello there"])
    with tracer.span("chat"):
        llm.invoke("hi", config={"callbacks": [tracer.callback()]})
    llm_span = next(s for s in mem.get_finished_spans() if s.attributes.get("agentforge.span_kind") == "llm")
    assert llm_span.attributes["gen_ai.operation.name"] == "chat"
    assert "gen_ai.request.model" in llm_span.attributes
    assert llm_span.attributes["gen_ai.usage.input_tokens"] >= 0


def test_errors_become_error_status():
    tracer, _, mem = setup()
    with pytest.raises(ValueError), tracer.span("job"):
        raise ValueError("bad input")
    span = mem.get_finished_spans()[0]
    assert span.status.status_code == StatusCode.ERROR and "bad input" in span.status.description
    assert span.attributes["error.type"] == "ValueError"


def test_timestamps_are_wall_clock_and_durations_survive():
    tracer, _, mem = setup()
    with tracer.span("timed"):
        pass
    span = mem.get_finished_spans()[0]
    assert span.start_time > 10**18  # epoch nanoseconds, not the tracer's own clock
    assert span.end_time - span.start_time == pytest.approx(250_000_000, rel=0.01)


def test_traces_are_sent_once_each():
    tracer, _, mem = setup()
    for _ in range(3):
        with tracer.span("one"):
            pass
    assert len(mem.get_finished_spans()) == 3


def test_exporter_failures_do_not_break_the_traced_code():
    store = SpanStore()
    tracer = Tracer(store, clock=Ticker())
    store.listeners.append(lambda span: 1 / 0)
    with tracer.span("still works"):
        pass
    assert store.recent_traces()[0]["spans"] == 1


def test_langfuse_header_format_round_trips():
    raw = langfuse_headers("pk-lf-1", "sk-lf-2")
    assert raw.startswith("Authorization=Basic%20")
    assert parse_headers(raw)["Authorization"].startswith("Basic ")
    assert parse_headers("a=1, b=2") == {"a": "1", "b": "2"}


def test_otlp_exporter_needs_an_endpoint(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    with pytest.raises(ConfigError):
        otlp_exporter()


def test_real_otlp_http_export_reaches_a_collector():
    received = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received["path"] = self.path
            received["auth"] = self.headers.get("Authorization")
            received["type"] = self.headers.get("Content-Type")
            received["bytes"] = len(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        exporter = otlp_exporter(f"http://127.0.0.1:{server.server_port}/api/public/otel", langfuse_headers("pk", "sk"))
        store = SpanStore()
        tracer = Tracer(store)
        sink = OtelSink(exporter, store, batch=False)
        with tracer.span("hello"):
            pass
        sink.shutdown()
    finally:
        server.shutdown()
    assert received["path"] == "/api/public/otel/v1/traces"
    assert received["auth"].startswith("Basic ") and received["type"] == "application/x-protobuf"
    assert received["bytes"] > 50

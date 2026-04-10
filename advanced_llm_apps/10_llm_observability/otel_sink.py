"""Send finished traces to any OpenTelemetry backend: Jaeger, Grafana Tempo, Langfuse, Datadog and so on.
Attribute names follow the gen_ai conventions, so the model, token counts and errors show up in those tools."""

import base64
import os
from typing import Any

from llm_observability import Span, SpanStore

from agentforge.errors import ConfigError

TRACER_NAME = "agentforge.observability"


def langfuse_headers(public_key: str, secret_key: str) -> str:
    """Langfuse takes OTLP with basic auth, in the header format the OTEL_EXPORTER_OTLP_HEADERS variable uses"""
    token = base64.b64encode(f"{public_key}:{secret_key}".encode()).decode()
    return f"Authorization=Basic%20{token}"


def parse_headers(raw: str) -> dict[str, str]:
    headers = {}
    for pair in raw.split(","):
        if "=" in pair:
            key, _, value = pair.partition("=")
            headers[key.strip()] = value.strip().replace("%20", " ")
    return headers


def otlp_exporter(endpoint: str | None = None, headers: str | None = None) -> Any:
    """endpoint is the base url of the backend, and falls back to the standard OTEL_EXPORTER_OTLP_ENDPOINT variable"""
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    except ImportError as exc:
        raise ConfigError("install the otel extra: pip install 'agentforge[otel]'") from exc
    base = (endpoint or os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")).rstrip("/")
    if not base:
        raise ConfigError("set OTEL_EXPORTER_OTLP_ENDPOINT or pass an endpoint")
    raw_headers = headers if headers is not None else os.environ.get("OTEL_EXPORTER_OTLP_HEADERS", "")
    return OTLPSpanExporter(endpoint=f"{base}/v1/traces", headers=parse_headers(raw_headers), timeout=10)


class OtelSink:
    """Pass the exporter you want. Spans are sent when the root span of a trace finishes,
    because that is the point where the parent child links of the whole trace are known."""

    def __init__(
        self, exporter: Any, store: SpanStore, service_name: str = "agentforge", batch: bool = True, clock: Any = None
    ):
        try:
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor
        except ImportError as exc:
            raise ConfigError("install the otel extra: pip install 'agentforge[otel]'") from exc
        self.provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
        self.provider.add_span_processor(BatchSpanProcessor(exporter) if batch else SimpleSpanProcessor(exporter))
        self.tracer = self.provider.get_tracer(TRACER_NAME)
        self.store = store
        # the tracer clock counts from an arbitrary point, so pin it to the wall clock once and offset from there
        import time

        self._clock = clock or time.perf_counter
        self._anchor_clock = self._clock()
        self._anchor_ns = time.time_ns()
        store.listeners.append(self.on_span)

    def _ns(self, seconds: float) -> int:
        return self._anchor_ns + int((seconds - self._anchor_clock) * 1e9)

    def on_span(self, span: Span) -> None:
        if span.parent_id is None:
            self.export_trace(span.trace_id)

    def export_trace(self, trace_id: str) -> int:
        from opentelemetry import trace as otel
        from opentelemetry.trace import SpanKind, Status, StatusCode

        rows = self.store.trace(trace_id)
        contexts: dict[str, Any] = {}
        for row in rows:  # rows come sorted by start time, so a parent is always created before its children
            parent = contexts.get(row["parent_id"]) if row["parent_id"] else None
            is_llm = row["kind"] == "llm"
            attrs: dict[str, Any] = {"agentforge.trace_id": row["trace_id"], "agentforge.span_kind": row["kind"]}
            if is_llm:
                attrs.update(
                    {
                        "gen_ai.operation.name": "chat",
                        "gen_ai.request.model": row["model"],
                        "gen_ai.response.model": row["model"],
                        "gen_ai.usage.input_tokens": row["input_tokens"],
                        "gen_ai.usage.output_tokens": row["output_tokens"],
                        "agentforge.cost_usd": row["cost"],
                    }
                )
            start = self._ns(row["started"])
            otel_span = self.tracer.start_span(
                row["name"],
                context=otel.set_span_in_context(parent) if parent else None,
                kind=SpanKind.CLIENT if is_llm else SpanKind.INTERNAL,
                attributes=attrs,
                start_time=start,
            )
            if row["error"]:
                otel_span.set_status(Status(StatusCode.ERROR, row["error"][:200]))
                otel_span.set_attribute("error.type", row["error"].split(":")[0])
            otel_span.end(end_time=start + int(row["duration_ms"] * 1e6))
            contexts[row["span_id"]] = otel_span
        return len(rows)

    def flush(self) -> None:
        self.provider.force_flush()

    def shutdown(self) -> None:
        self.provider.shutdown()

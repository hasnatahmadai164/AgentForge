"""Tracing for llm apps. Spans nest through a context variable, token usage is turned into
cost, and everything lands in sqlite so you can query slow or expensive calls later."""

import contextvars
import json
import sqlite3
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from agentforge.log import get_logger
from agentforge.utils.ids import new_id

log = get_logger(__name__)

PRICES_PER_MILLION: dict[str, tuple[float, float]] = {
    # model prefix: (input, output) in dollars per million tokens
    "gpt-4o-mini": (0.15, 0.6),
    "gpt-4o": (2.5, 10.0),
    "gpt-4.1": (2.0, 8.0),
    "llama": (0.0, 0.0),
    "qwen": (0.0, 0.0),
}

_current: contextvars.ContextVar["Span | None"] = contextvars.ContextVar("current_span", default=None)


def price_for(model: str) -> tuple[float, float]:
    # longest prefix wins so gpt-4o-mini does not get priced as gpt-4o
    for prefix in sorted(PRICES_PER_MILLION, key=len, reverse=True):
        if model.startswith(prefix):
            return PRICES_PER_MILLION[prefix]
    return (0.0, 0.0)


def cost_of(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = price_for(model)
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None
    name: str
    kind: str = "span"
    started: float = 0.0
    ended: float = 0.0
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    error: str = ""
    attrs: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        return round((self.ended - self.started) * 1000, 2)


class SpanStore:
    def __init__(self, path: str | Path = ":memory:"):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        # called after every save, this is where exporters such as the otel sink hook in
        self.listeners: list[Callable[[Span], None]] = []
        with self.lock, self.conn:
            self.conn.execute(
                "create table if not exists spans (trace_id text, span_id text primary key, parent_id text,"
                " name text, kind text, duration_ms real, model text, input_tokens int, output_tokens int,"
                " cost real, error text, attrs text, started real)"
            )
            self.conn.execute("create index if not exists idx_trace on spans(trace_id)")

    def save(self, s: Span) -> None:
        with self.lock, self.conn:
            self.conn.execute(
                "insert or replace into spans values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    s.trace_id,
                    s.span_id,
                    s.parent_id,
                    s.name,
                    s.kind,
                    s.duration_ms,
                    s.model,
                    s.input_tokens,
                    s.output_tokens,
                    s.cost,
                    s.error,
                    json.dumps(s.attrs, default=str),
                    s.started,
                ),
            )
        for listener in self.listeners:
            try:
                listener(s)
            except Exception:  # an exporter problem must never break the app that is being traced
                log.warning("span listener failed", exc_info=True)

    def _rows(self, sql: str, args: tuple[object, ...] = ()) -> list[dict[str, Any]]:
        with self.lock:
            cur = self.conn.execute(sql, args)
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]

    def trace(self, trace_id: str) -> list[dict[str, Any]]:
        return self._rows("select * from spans where trace_id = ? order by started", (trace_id,))

    def recent_traces(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._rows(
            "select trace_id, min(started) as started, count(*) as spans, sum(cost) as cost,"
            " sum(input_tokens + output_tokens) as tokens, max(error != '') as has_error"
            " from spans group by trace_id order by started desc limit ?",
            (limit,),
        )

    def slowest(self, limit: int = 10) -> list[dict[str, Any]]:
        return self._rows("select * from spans where kind = 'llm' order by duration_ms desc limit ?", (limit,))

    def summary(self) -> dict[str, Any]:
        rows = self._rows(
            "select model, count(*) as calls, sum(input_tokens) as input_tokens,"
            " sum(output_tokens) as output_tokens, round(sum(cost), 6) as cost,"
            " round(avg(duration_ms), 2) as avg_ms, sum(error != '') as errors"
            " from spans where kind = 'llm' group by model"
        )
        return {"models": rows, "total_cost": round(sum(r["cost"] or 0 for r in rows), 6)}


class Tracer:
    def __init__(self, store: SpanStore, clock: Any = time.perf_counter):
        self.store = store
        self.clock = clock

    @contextmanager
    def span(self, name: str, kind: str = "span", **attrs: Any):  # type: ignore[no-untyped-def]
        parent = _current.get()
        s = Span(
            trace_id=parent.trace_id if parent else new_id("tr_"),
            span_id=new_id("sp_"),
            parent_id=parent.span_id if parent else None,
            name=name,
            kind=kind,
            started=self.clock(),
            attrs=dict(attrs),
        )
        token = _current.set(s)
        try:
            yield s
        except Exception as exc:
            s.error = f"{exc.__class__.__name__}: {exc}"
            raise
        finally:
            s.ended = self.clock()
            _current.reset(token)
            self.store.save(s)

    def callback(self) -> "TraceCallback":
        return TraceCallback(self)


class TraceCallback(BaseCallbackHandler):
    """attach with callbacks=[tracer.callback()] and every model call becomes an llm span"""

    def __init__(self, tracer: Tracer):
        self.tracer = tracer
        self.open: dict[UUID, Span] = {}

    def _start(self, run_id: UUID, serialized: dict[str, Any] | None, kwargs: dict[str, Any]) -> None:
        parent = _current.get()
        name = (
            ((serialized or {}).get("kwargs") or {}).get("model_name")
            or kwargs.get("invocation_params", {}).get("model")
            or "llm"
        )
        self.open[run_id] = Span(
            trace_id=parent.trace_id if parent else new_id("tr_"),
            span_id=new_id("sp_"),
            parent_id=parent.span_id if parent else None,
            name=str(name),
            kind="llm",
            model=str(name),
            started=self.tracer.clock(),
        )

    def on_chat_model_start(self, serialized: dict[str, Any], messages: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self._start(run_id, serialized, kwargs)

    def on_llm_start(self, serialized: dict[str, Any], prompts: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self._start(run_id, serialized, kwargs)

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        s = self.open.pop(run_id, None)
        if not s:
            return
        for gens in response.generations:
            for gen in gens:
                usage = getattr(getattr(gen, "message", None), "usage_metadata", None) or {}
                s.input_tokens += usage.get("input_tokens", 0)
                s.output_tokens += usage.get("output_tokens", 0)
        if response.llm_output and response.llm_output.get("model_name"):
            s.model = response.llm_output["model_name"]
        s.cost = cost_of(s.model, s.input_tokens, s.output_tokens)
        s.ended = self.tracer.clock()
        self.tracer.store.save(s)

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        s = self.open.pop(run_id, None)
        if s:
            s.error = f"{error.__class__.__name__}: {error}"
            s.ended = self.tracer.clock()
            self.tracer.store.save(s)

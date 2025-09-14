import threading
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult


@dataclass
class LLMCallRecord:
    latency: float
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""


@dataclass
class UsageTracker(BaseCallbackHandler):
    """pass in callbacks=[tracker] and read totals afterwards"""

    records: list[LLMCallRecord] = field(default_factory=list)
    _starts: dict[UUID, float] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def on_chat_model_start(self, serialized: dict[str, Any], messages: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self._starts[run_id] = time.perf_counter()

    def on_llm_start(self, serialized: dict[str, Any], prompts: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self._starts[run_id] = time.perf_counter()

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        started = self._starts.pop(run_id, None)
        latency = time.perf_counter() - started if started else 0.0
        in_tok = out_tok = 0
        model = ""
        for gens in response.generations:
            for gen in gens:
                usage = getattr(getattr(gen, "message", None), "usage_metadata", None) or {}
                in_tok += usage.get("input_tokens", 0)
                out_tok += usage.get("output_tokens", 0)
        if response.llm_output:
            model = response.llm_output.get("model_name", "")
        with self._lock:
            self.records.append(LLMCallRecord(latency, in_tok, out_tok, model))

    @property
    def calls(self) -> int:
        return len(self.records)

    @property
    def total_tokens(self) -> int:
        return sum(r.input_tokens + r.output_tokens for r in self.records)

    @property
    def total_latency(self) -> float:
        return sum(r.latency for r in self.records)

    def summary(self) -> dict[str, float | int]:
        return {
            "calls": self.calls,
            "input_tokens": sum(r.input_tokens for r in self.records),
            "output_tokens": sum(r.output_tokens for r in self.records),
            "latency_s": round(self.total_latency, 3),
        }

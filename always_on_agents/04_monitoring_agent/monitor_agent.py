import asyncio
import statistics
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import httpx
from langchain_core.language_models.chat_models import BaseChatModel

INCIDENT = """You are an on call assistant. Write a two sentence incident note for the alert below.
State what is wrong, since when, and one thing to check first. No speculation beyond the data.

Alert: {kind} on {target}
Recent checks (newest last):
{history}"""


@dataclass
class Target:
    name: str
    url: str
    expect_status: int = 200


@dataclass
class CheckResult:
    target: str
    ok: bool
    latency_ms: float
    status: int | None = None
    error: str = ""


@dataclass
class Alert:
    target: str
    kind: str  # down, slow, recovered
    message: str


Probe = Callable[[Target], Awaitable[CheckResult]]
Alerter = Callable[[Alert], Awaitable[None]]


def http_probe(client: httpx.AsyncClient, timeout: float = 5.0) -> Probe:
    async def probe(target: Target) -> CheckResult:
        started = time.perf_counter()
        try:
            resp = await client.get(target.url, timeout=timeout)
        except httpx.HTTPError as exc:
            return CheckResult(target.name, False, (time.perf_counter() - started) * 1000, error=type(exc).__name__)
        ms = (time.perf_counter() - started) * 1000
        return CheckResult(target.name, resp.status_code == target.expect_status, ms, resp.status_code)

    return probe


@dataclass
class TargetState:
    window: deque[float] = field(default_factory=lambda: deque(maxlen=60))
    history: deque[CheckResult] = field(default_factory=lambda: deque(maxlen=8))
    consecutive_failures: int = 0
    down: bool = False
    last_alert_at: dict[str, float] = field(default_factory=dict)

    def zscore(self, value: float, min_samples: int = 10) -> float:
        if len(self.window) < min_samples:
            return 0.0
        mean = statistics.fmean(self.window)
        spread = statistics.pstdev(self.window) or max(mean * 0.05, 1.0)
        return (value - mean) / spread


class MonitorAgent:
    def __init__(
        self,
        llm: BaseChatModel,
        targets: list[Target],
        probe: Probe,
        alerter: Alerter,
        failures_to_alert: int = 2,
        z_threshold: float = 4.0,
        cooldown: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.llm = llm
        self.targets = {t.name: t for t in targets}
        self.probe = probe
        self.alerter = alerter
        self.failures_to_alert = failures_to_alert
        self.z_threshold = z_threshold
        self.cooldown = cooldown
        self.clock = clock
        self.state = {t.name: TargetState() for t in targets}

    async def _describe(self, alert_kind: str, target: str) -> str:
        state = self.state[target]
        lines = [f"- ok={r.ok} status={r.status} {r.latency_ms:.0f}ms {r.error}".strip() for r in state.history]
        try:
            reply = await self.llm.ainvoke(INCIDENT.format(kind=alert_kind, target=target, history="\n".join(lines)))
            return str(reply.content).strip()
        except Exception:
            # alerts must go out even when the model is down, that is exactly when you need them
            return f"{alert_kind} detected on {target}"

    def _cooling(self, state: TargetState, kind: str) -> bool:
        last = state.last_alert_at.get(kind)
        return last is not None and self.clock() - last < self.cooldown

    async def _fire(self, state: TargetState, target: str, kind: str) -> Alert | None:
        if kind != "recovered" and self._cooling(state, kind):
            return None
        state.last_alert_at[kind] = self.clock()
        alert = Alert(target, kind, await self._describe(kind, target))
        await self.alerter(alert)
        return alert

    async def _evaluate(self, result: CheckResult) -> Alert | None:
        state = self.state[result.target]
        state.history.append(result)
        if not result.ok:
            state.consecutive_failures += 1
            if state.consecutive_failures >= self.failures_to_alert and not state.down:
                state.down = True
                return await self._fire(state, result.target, "down")
            return None
        was_down = state.down
        state.consecutive_failures = 0
        state.down = False
        if was_down:
            return await self._fire(state, result.target, "recovered")
        slow = state.zscore(result.latency_ms) > self.z_threshold
        if not slow:
            # outliers stay out of the baseline, otherwise one bad spell makes the next one look normal
            state.window.append(result.latency_ms)
        if slow:
            return await self._fire(state, result.target, "slow")
        return None

    async def tick(self) -> list[Alert]:
        results = await asyncio.gather(*(self.probe(t) for t in self.targets.values()))
        fired = [await self._evaluate(r) for r in results]
        return [a for a in fired if a]

    def snapshot(self) -> dict[str, dict]:
        out = {}
        for name, st in self.state.items():
            last = st.history[-1] if st.history else None
            out[name] = {
                "down": st.down,
                "consecutive_failures": st.consecutive_failures,
                "last_latency_ms": round(last.latency_ms, 1) if last else None,
                "mean_latency_ms": round(statistics.fmean(st.window), 1) if st.window else None,
            }
        return out

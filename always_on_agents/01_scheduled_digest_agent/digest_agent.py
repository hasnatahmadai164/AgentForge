import asyncio
import json
import logging
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel

log = logging.getLogger("agentforge.digest")

SUMMARIZE = """Write a short digest of these items for a busy reader.
Group related items, lead with what matters most, and keep it under 120 words.

Items:
{items}"""

Source = Callable[[], Awaitable[list[str]]]
Sink = Callable[[str], Awaitable[None]]
Clock = Callable[[], float]
Sleeper = Callable[[float], Awaitable[None]]


@dataclass
class RunStats:
    runs: int = 0
    failures: int = 0
    consecutive_failures: int = 0
    last_error: str = ""
    last_run_at: float = 0.0
    skipped_overlap: int = 0


class DigestAgent:
    """wakes up on an interval, gathers items, writes a digest, delivers it. keeps going when things break"""

    def __init__(
        self,
        llm: BaseChatModel,
        source: Source,
        sinks: list[Sink],
        interval: float = 3600,
        jitter: float = 0.1,
        max_backoff: float = 900,
        clock: Clock = time.time,
        sleeper: Sleeper = asyncio.sleep,
    ):
        self.llm = llm
        self.source = source
        self.sinks = sinks
        self.interval = interval
        self.jitter = jitter
        self.max_backoff = max_backoff
        self.clock = clock
        self.sleeper = sleeper
        self.stats = RunStats()
        self._running = asyncio.Lock()
        self._stop = asyncio.Event()

    def next_delay(self) -> float:
        failures = self.stats.consecutive_failures
        base = self.interval if failures == 0 else min(self.max_backoff, 5 * 2 ** (failures - 1))
        # spread runs out a bit so many agents do not all hit a service at the same second
        return base * (1 + random.uniform(-self.jitter, self.jitter))

    async def run_once(self) -> str | None:
        if self._running.locked():
            self.stats.skipped_overlap += 1
            return None
        async with self._running:
            self.stats.runs += 1
            self.stats.last_run_at = self.clock()
            try:
                items = await self.source()
                if not items:
                    self.stats.consecutive_failures = 0
                    return None
                prompt = SUMMARIZE.format(items="\n".join(f"- {i}" for i in items))
                digest = str((await self.llm.ainvoke(prompt)).content).strip()
                for sink in self.sinks:
                    await sink(digest)
            except Exception as exc:
                self.stats.failures += 1
                self.stats.consecutive_failures += 1
                self.stats.last_error = f"{type(exc).__name__}: {exc}"
                log.warning("digest run failed: %s", self.stats.last_error)
                return None
            self.stats.consecutive_failures = 0
            return digest

    async def run_forever(self) -> None:
        while not self._stop.is_set():
            await self.run_once()
            if self._stop.is_set():
                break
            await self.sleeper(self.next_delay())

    def stop(self) -> None:
        self._stop.set()


def file_sink(path: str | Path) -> Sink:
    async def write(digest: str) -> None:
        with Path(path).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"digest": digest}) + "\n")

    return write


@dataclass
class MemoryBuffer:
    """a trivial source for demos: items pushed over the api are drained on the next run"""

    items: list[str] = field(default_factory=list)

    def push(self, *items: str) -> None:
        self.items.extend(items)

    async def drain(self) -> list[str]:
        out, self.items = self.items, []
        return out

import asyncio
import hashlib
import hmac
import json
import logging
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

log = logging.getLogger("agentforge.webhook")

TRIAGE = """A new issue was opened on a project. Label it and suggest a first response.
Reply with json only: {{"labels": ["bug|feature|question|docs"], "priority": "low|medium|high", "reply": "friendly first reply"}}

Title: {title}

{body}"""


def sign(secret: str, payload: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def verify_signature(secret: str, payload: bytes, header: str | None) -> bool:
    if not header:
        return False
    # compare_digest so a wrong signature takes the same time as a nearly right one
    return hmac.compare_digest(sign(secret, payload), header)


@dataclass
class Event:
    id: str
    kind: str
    data: dict[str, Any]


@dataclass
class Outcome:
    event_id: str
    status: str  # done, failed, ignored
    detail: dict[str, Any] = field(default_factory=dict)


class IdempotencyCache:
    """providers retry webhooks, so remember recent delivery ids and ignore repeats"""

    def __init__(self, size: int = 1000):
        self.size = size
        self._ids: OrderedDict[str, None] = OrderedDict()

    def first_time(self, key: str) -> bool:
        if key in self._ids:
            self._ids.move_to_end(key)
            return False
        self._ids[key] = None
        while len(self._ids) > self.size:
            self._ids.popitem(last=False)
        return True


class WebhookAgent:
    def __init__(self, llm: BaseChatModel, workers: int = 2, queue_size: int = 100):
        self.llm = llm
        self.workers = workers
        self.queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=queue_size)
        self.outcomes: dict[str, Outcome] = {}
        self.dedupe = IdempotencyCache()
        self._tasks: list[asyncio.Task] = []

    def submit(self, event: Event) -> bool:
        """returns False for a duplicate, raises QueueFull when we are overloaded"""
        if not self.dedupe.first_time(event.id):
            return False
        self.queue.put_nowait(event)
        return True

    async def handle(self, event: Event) -> Outcome:
        if event.kind != "issues.opened":
            return Outcome(event.id, "ignored", {"reason": f"no handler for {event.kind}"})
        issue = event.data.get("issue", {})
        prompt = TRIAGE.format(title=issue.get("title", ""), body=str(issue.get("body", ""))[:2000])
        raw = str((await self.llm.ainvoke(prompt)).content)
        from agentforge.utils.json_utils import extract_json

        return Outcome(event.id, "done", extract_json(raw))

    async def _worker(self) -> None:
        while True:
            event = await self.queue.get()
            try:
                self.outcomes[event.id] = await self.handle(event)
            except Exception as exc:
                log.exception("event %s failed", event.id)
                self.outcomes[event.id] = Outcome(event.id, "failed", {"error": type(exc).__name__})
            finally:
                self.queue.task_done()

    def start(self) -> None:
        self._tasks = [asyncio.create_task(self._worker()) for _ in range(self.workers)]

    async def drain(self) -> None:
        await self.queue.join()

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []


def parse_event(headers: dict[str, str], body: bytes) -> Event:
    data = json.loads(body)
    kind = headers.get("x-event-type", "unknown")
    if data.get("action"):
        kind = f"{kind}.{data['action']}"
    return Event(headers.get("x-delivery-id") or hashlib.sha1(body).hexdigest(), kind, data)

import asyncio
import contextlib
import json
import sqlite3
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

Handler = Callable[[dict[str, Any]], Awaitable[Any]]


@dataclass
class Job:
    id: int
    kind: str
    payload: dict[str, Any]
    status: str
    attempts: int
    max_attempts: int
    error: str = ""
    result: str = ""


class JobStore:
    """jobs live in sqlite, so a crash or restart does not lose queued work"""

    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """create table if not exists jobs (
                id integer primary key autoincrement,
                kind text not null, payload text not null,
                status text not null default 'pending',
                attempts integer not null default 0, max_attempts integer not null default 3,
                run_at real not null, claimed_at real, error text default '', result text default ''
            )"""
        )
        self.conn.execute("create index if not exists idx_jobs_ready on jobs(status, run_at)")

    def enqueue(
        self, kind: str, payload: dict[str, Any], max_attempts: int = 3, delay: float = 0, now: float | None = None
    ) -> int:
        now = time.time() if now is None else now
        cur = self.conn.execute(
            "insert into jobs(kind, payload, max_attempts, run_at) values (?, ?, ?, ?)",
            (kind, json.dumps(payload), max_attempts, now + delay),
        )
        return int(cur.lastrowid or 0)

    def claim(self, now: float | None = None) -> Job | None:
        now = time.time() if now is None else now
        # single statement claim, two workers can never get the same row
        row = self.conn.execute(
            """update jobs set status='running', claimed_at=?, attempts=attempts+1
               where id = (select id from jobs where status='pending' and run_at <= ? order by run_at, id limit 1)
               returning *""",
            (now, now),
        ).fetchone()
        return self._job(row) if row else None

    def complete(self, job_id: int, result: Any) -> None:
        self.conn.execute(
            "update jobs set status='done', result=? where id=?", (json.dumps(result, default=str), job_id)
        )

    def fail(self, job: Job, error: str, now: float | None = None, base_delay: float = 2.0) -> str:
        now = time.time() if now is None else now
        if job.attempts >= job.max_attempts:
            self.conn.execute("update jobs set status='dead', error=? where id=?", (error, job.id))
            return "dead"
        delay = base_delay * 2 ** (job.attempts - 1)
        self.conn.execute(
            "update jobs set status='pending', error=?, run_at=? where id=?", (error, now + delay, job.id)
        )
        return "retry"

    def recover_stuck(self, older_than: float, now: float | None = None) -> int:
        now = time.time() if now is None else now
        cur = self.conn.execute(
            "update jobs set status='pending' where status='running' and claimed_at < ?", (now - older_than,)
        )
        return cur.rowcount

    def requeue_dead(self, job_id: int) -> bool:
        cur = self.conn.execute(
            "update jobs set status='pending', attempts=0, run_at=? where id=? and status='dead'", (time.time(), job_id)
        )
        return cur.rowcount == 1

    def get(self, job_id: int) -> Job | None:
        row = self.conn.execute("select * from jobs where id=?", (job_id,)).fetchone()
        return self._job(row) if row else None

    def by_status(self, status: str) -> list[Job]:
        return [self._job(r) for r in self.conn.execute("select * from jobs where status=? order by id", (status,))]

    @staticmethod
    def _job(row: sqlite3.Row) -> Job:
        return Job(
            row["id"],
            row["kind"],
            json.loads(row["payload"]),
            row["status"],
            row["attempts"],
            row["max_attempts"],
            row["error"] or "",
            row["result"] or "",
        )


class Worker:
    def __init__(
        self,
        store: JobStore,
        handlers: dict[str, Handler],
        concurrency: int = 3,
        poll: float = 0.5,
        base_delay: float = 2.0,
    ):
        self.store = store
        self.handlers = handlers
        self.concurrency = concurrency
        self.poll = poll
        self.base_delay = base_delay
        self._stop = asyncio.Event()
        self._tasks: list[asyncio.Task] = []

    async def process_one(self) -> bool:
        job = self.store.claim()
        if job is None:
            return False
        handler = self.handlers.get(job.kind)
        try:
            if handler is None:
                raise LookupError(f"no handler for kind {job.kind}")
            self.store.complete(job.id, await handler(job.payload))
        except Exception as exc:
            self.store.fail(job, f"{type(exc).__name__}: {exc}", base_delay=self.base_delay)
        return True

    async def _loop(self) -> None:
        while not self._stop.is_set():
            if not await self.process_one():
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop.wait(), timeout=self.poll)

    def start(self) -> None:
        self._stop.clear()
        self._tasks = [asyncio.create_task(self._loop()) for _ in range(self.concurrency)]

    async def stop(self, grace: float = 10.0) -> None:
        """let jobs that are already running finish, but do not pick up new ones"""
        self._stop.set()
        if self._tasks:
            await asyncio.wait(self._tasks, timeout=grace)
            for t in self._tasks:
                t.cancel()
        self._tasks = []


def summarize_handler(llm: BaseChatModel) -> Handler:
    async def handle(payload: dict[str, Any]) -> str:
        reply = await llm.ainvoke(f"Summarize in two sentences:\n\n{payload['text']}")
        return str(reply.content).strip()

    return handle

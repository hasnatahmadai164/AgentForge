"""Redis backed cache, rate limiter and job queue. Pass any redis-py client, so tests can use fakeredis."""

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

from agentforge.errors import RateLimitExceeded
from agentforge.state.protocols import Job


def redis_client(url: str) -> Any:
    try:
        import redis
    except ImportError as exc:
        from agentforge.errors import ConfigError

        raise ConfigError("install the redis extra: pip install 'agentforge[redis]'") from exc
    return redis.Redis.from_url(url, decode_responses=True)


class RedisCache:
    def __init__(self, client: Any, prefix: str = "af:cache:", ttl: int = 3600):
        self.client, self.prefix, self.ttl = client, prefix, ttl

    def get(self, key: str) -> Any | None:
        raw = self.client.get(self.prefix + key)
        return None if raw is None else json.loads(raw)

    def set(self, key: str, value: Any) -> None:
        self.client.set(self.prefix + key, json.dumps(value), ex=self.ttl)

    def delete(self, key: str) -> None:
        self.client.delete(self.prefix + key)


class RedisRateLimiter:
    """sliding window kept in a sorted set, so every worker and replica shares one count"""

    def __init__(
        self,
        client: Any,
        limit: int,
        window: float = 60.0,
        prefix: str = "af:rl:",
        clock: Callable[[], float] = time.time,
    ):
        self.client, self.limit, self.window, self.prefix, self.clock = client, limit, window, prefix, clock

    def check(self, key: str) -> None:
        now = self.clock()
        name = self.prefix + key
        member = f"{now}:{uuid.uuid4().hex[:8]}"
        pipe = self.client.pipeline(transaction=True)
        pipe.zremrangebyscore(name, 0, now - self.window)
        pipe.zadd(name, {member: now})
        pipe.zcard(name)
        pipe.zrange(name, 0, 0, withscores=True)
        pipe.expire(name, int(self.window) + 1)
        _, _, count, oldest, _ = pipe.execute()
        if count > self.limit:
            # a refused request must not count against the caller
            self.client.zrem(name, member)
            first = oldest[0][1] if oldest else now
            raise RateLimitExceeded(retry_after=max(0.0, first + self.window - now))


class RedisJobQueue:
    """reliable queue: a job is moved to an in flight list when handed out, and comes back if nobody acks it in time"""

    def __init__(
        self,
        client: Any,
        name: str = "default",
        visibility_timeout: float = 30.0,
        max_attempts: int = 3,
        clock: Callable[[], float] = time.time,
    ):
        self.client, self.visibility_timeout, self.max_attempts, self.clock = (
            client,
            visibility_timeout,
            max_attempts,
            clock,
        )
        base = f"af:q:{name}"
        self.pending, self.inflight, self.dead = f"{base}:pending", f"{base}:inflight", f"{base}:dead"
        self.jobs, self.deadlines, self.counter = f"{base}:jobs", f"{base}:deadlines", f"{base}:next_id"

    def push(self, payload: dict[str, Any]) -> str:
        job_id = str(self.client.incr(self.counter))
        self.client.hset(self.jobs, job_id, json.dumps({"payload": payload, "attempts": 0, "meta": {}}))
        self.client.lpush(self.pending, job_id)
        return job_id

    def _load(self, job_id: str) -> Job | None:
        raw = self.client.hget(self.jobs, job_id)
        if raw is None:
            return None
        data = json.loads(raw)
        return Job(job_id, data["payload"], data["attempts"], data["meta"])

    def _save(self, job: Job) -> None:
        self.client.hset(
            self.jobs, job.id, json.dumps({"payload": job.payload, "attempts": job.attempts, "meta": job.meta})
        )

    def _requeue_or_bury(self, job: Job) -> None:
        if job.attempts >= self.max_attempts:
            self.client.lpush(self.dead, job.id)
        else:
            self.client.lpush(self.pending, job.id)

    def reap(self) -> int:
        """give back jobs whose worker went quiet"""
        now, back = self.clock(), 0
        for job_id in self.client.lrange(self.inflight, 0, -1):
            deadline = self.client.hget(self.deadlines, job_id)
            expired = deadline is None or float(deadline) <= now
            # lrem tells us whether we won the race against another reaper
            if expired and self.client.lrem(self.inflight, 1, job_id):
                self.client.hdel(self.deadlines, job_id)
                job = self._load(job_id)
                if job:
                    self._requeue_or_bury(job)
                    back += 1
        return back

    def pop(self) -> Job | None:
        self.reap()
        job_id = self.client.rpoplpush(self.pending, self.inflight)  # atomic, the id is never in neither list
        if job_id is None:
            return None
        job = self._load(job_id)
        if job is None:
            self.client.lrem(self.inflight, 1, job_id)
            return None
        job.attempts += 1
        self._save(job)
        self.client.hset(self.deadlines, job_id, self.clock() + self.visibility_timeout)
        return job

    def ack(self, job_id: str) -> None:
        self.client.lrem(self.inflight, 1, job_id)
        self.client.hdel(self.deadlines, job_id)
        self.client.hdel(self.jobs, job_id)

    def fail(self, job_id: str, error: str) -> None:
        if not self.client.lrem(self.inflight, 1, job_id):
            return
        self.client.hdel(self.deadlines, job_id)
        job = self._load(job_id)
        if job:
            job.meta["last_error"] = error
            self._save(job)
            self._requeue_or_bury(job)

    def size(self) -> int:
        self.reap()
        return int(self.client.llen(self.pending))

    def dead_jobs(self) -> list[Job]:
        return [j for jid in self.client.lrange(self.dead, 0, -1) if (j := self._load(jid))]

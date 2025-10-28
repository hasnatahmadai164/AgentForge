"""The small interfaces that memory, Redis and Postgres backends all follow, so a service can swap them."""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Job:
    id: str
    payload: dict[str, Any]
    attempts: int = 0
    meta: dict[str, Any] = field(default_factory=dict)


class Cache(Protocol):
    def get(self, key: str) -> Any | None: ...

    def set(self, key: str, value: Any) -> None: ...


class RateLimiter(Protocol):
    def check(self, key: str) -> None:
        """raises RateLimitExceeded when the key is over its limit"""


class JobQueue(Protocol):
    def push(self, payload: dict[str, Any]) -> str: ...

    def pop(self) -> Job | None:
        """hands out one job and keeps it reserved until ack or fail, or until the reservation runs out"""

    def ack(self, job_id: str) -> None: ...

    def fail(self, job_id: str, error: str) -> None:
        """puts the job back for another try, or parks it as dead after too many attempts"""

    def size(self) -> int: ...

    def dead_jobs(self) -> list[Job]: ...

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

from agentforge.errors import RateLimitExceeded


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                raise RateLimitExceeded(retry_after=hits[0] + self.window - now)
            hits.append(now)


def rate_limited(request: Request) -> None:
    limiter: SlidingWindowLimiter | None = getattr(request.app.state, "limiter", None)
    if limiter is None:
        return
    key = request.headers.get("x-api-key") or (request.client.host if request.client else "anon")
    limiter.check(key)

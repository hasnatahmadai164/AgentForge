import time
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window
        self.clock = clock
        # TODO: add whatever state you need

    def allow(self, key: str) -> bool:
        """True when the request is allowed. It is recorded only when allowed."""
        # TODO
        raise NotImplementedError

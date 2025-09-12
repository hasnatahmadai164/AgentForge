import pytest

from agentforge.cache import TTLCache
from agentforge.retry import with_retry


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_ttl_expiry_and_stats():
    clock = Clock()
    cache = TTLCache(maxsize=10, ttl=5, clock=clock)
    cache.set("a", 1)
    assert cache.get("a") == 1
    clock.now = 6
    assert cache.get("a") is None
    assert (cache.hits, cache.misses) == (1, 1)


def test_lru_eviction():
    cache = TTLCache(maxsize=2, ttl=100)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.get("a")
    cache.set("c", 3)
    assert cache.get("b") is None
    assert cache.get("a") == 1


def test_retry_eventually_succeeds():
    calls = {"n": 0}

    @with_retry(attempts=3, base=0.001, cap=0.002)
    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("nope")
        return "ok"

    assert flaky() == "ok"
    assert calls["n"] == 3


def test_retry_gives_up():
    @with_retry(attempts=2, base=0.001, cap=0.002, on=(ValueError,))
    def always():
        raise ValueError("bad")

    with pytest.raises(ValueError):
        always()


async def test_retry_async():
    calls = {"n": 0}

    @with_retry(attempts=2, base=0.001, cap=0.002)
    async def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("once")
        return 5

    assert await flaky() == 5

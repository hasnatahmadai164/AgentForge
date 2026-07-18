from ex_rate_limiter import SlidingWindowLimiter


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_allows_up_to_the_limit():
    limiter = SlidingWindowLimiter(3, 60, Clock())
    assert [limiter.allow("a") for _ in range(4)] == [True, True, True, False]


def test_keys_are_independent():
    limiter = SlidingWindowLimiter(1, 60, Clock())
    assert limiter.allow("a") and limiter.allow("b") and not limiter.allow("a")


def test_window_slides():
    clock = Clock()
    limiter = SlidingWindowLimiter(2, 10, clock)
    assert limiter.allow("a")
    clock.now += 6
    assert limiter.allow("a")
    assert not limiter.allow("a")
    clock.now += 5  # the first hit is now 11 seconds old, the second only 5
    assert limiter.allow("a")
    assert not limiter.allow("a")


def test_a_hit_exactly_window_old_is_out():
    clock = Clock()
    limiter = SlidingWindowLimiter(1, 10, clock)
    assert limiter.allow("a")
    clock.now += 10
    assert limiter.allow("a")


def test_refused_requests_do_not_extend_the_block():
    clock = Clock()
    limiter = SlidingWindowLimiter(1, 10, clock)
    assert limiter.allow("a")
    for _ in range(5):
        clock.now += 1
        assert not limiter.allow("a")
    clock.now += 5  # 10 seconds since the one allowed hit
    assert limiter.allow("a")

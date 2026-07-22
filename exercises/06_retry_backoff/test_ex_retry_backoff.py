import pytest
from ex_retry_backoff import retry


class Flaky:
    def __init__(self, failures, error=TimeoutError):
        self.failures, self.error, self.calls = failures, error, 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error(f"fail {self.calls}")
        return "ok"


def test_success_on_the_first_try_never_sleeps():
    delays = []
    assert retry(Flaky(0), sleep=delays.append) == "ok"
    assert delays == []


def test_delays_double():
    delays = []
    assert retry(Flaky(3), attempts=4, base_delay=0.5, sleep=delays.append) == "ok"
    assert delays == [0.5, 1.0, 2.0]


def test_gives_up_and_raises_the_last_error():
    fn, delays = Flaky(10), []
    with pytest.raises(TimeoutError, match="fail 3"):
        retry(fn, attempts=3, sleep=delays.append)
    assert fn.calls == 3 and len(delays) == 2  # no sleep after the final failure


def test_other_errors_are_not_retried():
    fn = Flaky(5, error=KeyError)
    with pytest.raises(KeyError):
        retry(fn, retry_on=(TimeoutError,), sleep=lambda s: None)
    assert fn.calls == 1


def test_attempts_must_be_positive():
    with pytest.raises(ValueError):
        retry(Flaky(0), attempts=0)

from collections.abc import Callable
from typing import Any, TypeVar

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_random_exponential

F = TypeVar("F", bound=Callable[..., Any])


def with_retry(
    attempts: int = 3,
    base: float = 0.5,
    cap: float = 8.0,
    on: tuple[type[BaseException], ...] = (Exception,),
) -> Callable[[F], F]:
    """exponential backoff with jitter, works for sync and async functions"""

    def deco(fn: F) -> F:
        wrapped = retry(
            stop=stop_after_attempt(attempts),
            wait=wait_random_exponential(multiplier=base, max=cap),
            retry=retry_if_exception_type(on),
            reraise=True,
        )(fn)
        return wrapped  # type: ignore[return-value]

    return deco

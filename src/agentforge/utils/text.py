import re
from collections.abc import Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")

_ws = re.compile(r"\s+")
_word = re.compile(r"[a-z0-9]+")


def normalize_ws(text: str) -> str:
    return _ws.sub(" ", text).strip()


def truncate(text: str, limit: int, suffix: str = "...") -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - len(suffix))] + suffix


def words(text: str) -> list[str]:
    return _word.findall(text.lower())


def batched(items: Iterable[T], size: int) -> Iterator[list[T]]:
    batch: list[T] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch

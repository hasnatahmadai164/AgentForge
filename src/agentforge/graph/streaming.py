import json
from collections.abc import AsyncIterator, Iterator
from typing import Any


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def stream_chunks(chunks: Iterator[Any]) -> Iterator[str]:
    try:
        for chunk in chunks:
            text = getattr(chunk, "content", chunk)
            if text:
                yield sse("token", {"text": str(text)})
        yield sse("done", {})
    except Exception as exc:
        yield sse("error", {"message": exc.__class__.__name__})


async def astream_chunks(chunks: AsyncIterator[Any]) -> AsyncIterator[str]:
    try:
        async for chunk in chunks:
            text = getattr(chunk, "content", chunk)
            if text:
                yield sse("token", {"text": str(text)})
        yield sse("done", {})
    except Exception as exc:
        yield sse("error", {"message": exc.__class__.__name__})

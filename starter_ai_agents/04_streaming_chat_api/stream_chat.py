import time
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from agentforge.graph.streaming import sse
from agentforge.tokens import count_tokens

SYSTEM = "You are a helpful assistant. Answer in plain text."


class StreamChat:
    def __init__(self, llm: BaseChatModel, system: str = SYSTEM):
        self.llm = llm
        self.system = system

    async def events(self, message: str) -> AsyncIterator[dict[str, Any]]:
        started = time.perf_counter()
        first_token_at: float | None = None
        pieces: list[str] = []
        async for chunk in self.llm.astream([SystemMessage(content=self.system), HumanMessage(content=message)]):
            text = str(chunk.content)
            if not text:
                continue
            if first_token_at is None:
                first_token_at = time.perf_counter() - started
            pieces.append(text)
            yield {"event": "token", "data": {"text": text}}
        total = time.perf_counter() - started
        yield {
            "event": "done",
            "data": {
                "output_tokens": count_tokens("".join(pieces)),
                "time_to_first_token_s": round(first_token_at or total, 4),
                "total_s": round(total, 4),
            },
        }

    async def sse_stream(self, message: str, is_disconnected=None) -> AsyncIterator[str]:  # type: ignore[no-untyped-def]
        try:
            async for event in self.events(message):
                # stop paying for tokens nobody is reading
                if is_disconnected is not None and await is_disconnected():
                    return
                yield sse(event["event"], event["data"])
        except Exception as exc:
            yield sse("error", {"message": type(exc).__name__})

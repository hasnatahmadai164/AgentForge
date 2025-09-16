import hashlib
import math
from collections import deque
from collections.abc import Callable, Iterator
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import Field

from agentforge.utils.json_utils import extract_json
from agentforge.utils.text import words

Responder = Callable[[list[BaseMessage]], "str | AIMessage"]


def _echo(messages: list[BaseMessage]) -> str:
    last = messages[-1].content if messages else ""
    return f"fake reply to: {str(last)[:80]}"


class FakeChatModel(BaseChatModel):
    """deterministic chat model for tests and offline dev, no network needed"""

    responder: Responder | None = None
    calls: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "agentforge-fake"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        out = self.responder(messages) if self.responder else _echo(messages)
        # fresh copy each time, graph state merges messages by id
        msg = out.model_copy(update={"id": None}) if isinstance(out, AIMessage) else AIMessage(content=out)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        self.calls.append(list(messages))
        out = self.responder(messages) if self.responder else _echo(messages)
        if isinstance(out, AIMessage):
            yield ChatGenerationChunk(message=AIMessageChunk(content=out.content, tool_calls=out.tool_calls))
            return
        # one word per chunk so streaming code has something to chew on
        parts = out.split(" ")
        for i, part in enumerate(parts):
            text = part if i == len(parts) - 1 else part + " "
            yield ChatGenerationChunk(message=AIMessageChunk(content=text))

    def bind_tools(self, tools: Any, **kwargs: Any) -> "FakeChatModel":
        return self

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        def parse(msg: AIMessage) -> Any:
            data = extract_json(str(msg.content))
            if hasattr(schema, "model_validate"):
                return schema.model_validate(data)
            return data

        return self | RunnableLambda(parse)

    @classmethod
    def scripted(cls, replies: list[str | AIMessage]) -> "FakeChatModel":
        queue = deque(replies)
        last: list[str | AIMessage] = [replies[-1]] if replies else [""]

        def responder(_: list[BaseMessage]) -> str | AIMessage:
            if queue:
                last[0] = queue.popleft()
            return last[0]

        return cls(responder=responder)

    @classmethod
    def from_rules(cls, rules: dict[str, str], default: str = "ok") -> "FakeChatModel":
        # first rule whose key shows up in the prompt wins
        def responder(messages: list[BaseMessage]) -> str:
            blob = "\n".join(str(m.content) for m in messages)
            for key, reply in rules.items():
                if key in blob:
                    return reply
            return default

        return cls(responder=responder)


class HashEmbeddings(Embeddings):
    """bag of words hashed into a fixed size vector, good enough to test retrieval"""

    def __init__(self, dim: int = 256):
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for w in words(text):
            h = int(hashlib.md5(w.encode()).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

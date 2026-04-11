"""The pieces a real agent endpoint needs, wired together: guardrails, persistent
sessions, a tool loop, usage tracking and streaming. Use this as a starting template."""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool

from agentforge.graph import build_react_graph
from agentforge.graph.streaming import sse
from agentforge.guardrails import Guard
from agentforge.guardrails.guard import GuardResult
from agentforge.guardrails.output import limit_output
from agentforge.memory import SQLiteChatHistory
from agentforge.memory.window import window_messages
from agentforge.tools.math_tools import calculator, current_time
from agentforge.tracing import UsageTracker

SYSTEM = "You are a reliable assistant. Use tools when they help and say so when you are unsure."
REFUSAL = "I can't help with that request."


@dataclass
class AgentReply:
    answer: str
    session_id: str
    tools_used: list[str] = field(default_factory=list)
    usage: dict[str, float | int] = field(default_factory=dict)
    blocked: bool = False
    redactions: list[str] = field(default_factory=list)


@dataclass
class AgentService:
    llm: BaseChatModel
    db_path: str | Path = "sessions.db"
    tools: Sequence[BaseTool] = (calculator, current_time)
    guard: Guard = field(default_factory=Guard)
    window: int = 12
    max_steps: int = 8
    history_factory: Callable[[str], SQLiteChatHistory] | None = None

    def __post_init__(self) -> None:
        self.graph = build_react_graph(self.llm, list(self.tools), SYSTEM)

    def history(self, session_id: str) -> SQLiteChatHistory:
        if self.history_factory:
            return self.history_factory(session_id)
        return SQLiteChatHistory(session_id, self.db_path)

    def _prepare(self, session_id: str, message: str) -> tuple[GuardResult, list[BaseMessage] | None]:
        """messages come back as None when the guard blocks the request"""
        verdict = self.guard.check_input(message)
        if not verdict.allowed:
            return verdict, None
        past = window_messages(self.history(session_id).messages, self.window)
        return verdict, [*past, HumanMessage(content=verdict.text)]

    def chat(self, session_id: str, message: str) -> AgentReply:
        verdict, messages = self._prepare(session_id, message)
        if messages is None:
            return AgentReply(REFUSAL, session_id, blocked=True)
        tracker = UsageTracker()
        # recursion_limit counts graph steps, two per tool round trip
        result = self.graph.invoke(
            {"messages": messages},
            config={"callbacks": [tracker], "recursion_limit": self.max_steps * 2 + 1},
        )
        new = result["messages"][len(messages) :]
        tools_used = [tc["name"] for m in new if isinstance(m, AIMessage) for tc in m.tool_calls]
        clean = self.guard.check_output(str(result["messages"][-1].content))
        answer = limit_output(clean.text)
        # store the guarded text so redacted data never lands in the session db
        self.history(session_id).add_messages([messages[-1], AIMessage(content=answer)])
        return AgentReply(
            answer,
            session_id,
            tools_used,
            tracker.summary(),
            redactions=sorted(set(verdict.redactions) | set(clean.redactions)),
        )

    def stream(self, session_id: str, message: str) -> Iterator[str]:
        """server sent events: step per tool call, then the answer, then done"""
        _, messages = self._prepare(session_id, message)
        if messages is None:
            yield sse("blocked", {"message": REFUSAL})
            yield sse("done", {})
            return
        final = ""
        try:
            for update in self.graph.stream(
                {"messages": messages}, config={"recursion_limit": self.max_steps * 2 + 1}, stream_mode="updates"
            ):
                for payload in update.values():
                    for m in payload.get("messages", []):
                        if isinstance(m, AIMessage) and m.tool_calls:
                            for tc in m.tool_calls:
                                yield sse("tool_call", {"name": tc["name"], "args": tc["args"]})
                        elif isinstance(m, ToolMessage):
                            yield sse("tool_result", {"name": m.name, "content": str(m.content)[:300]})
                        elif isinstance(m, AIMessage):
                            final = str(m.content)
        except Exception as exc:
            yield sse("error", {"message": exc.__class__.__name__})
            return
        answer = limit_output(self.guard.check_output(final).text)
        self.history(session_id).add_messages([messages[-1], AIMessage(content=answer)])
        yield sse("answer", {"text": answer})
        yield sse("done", {})

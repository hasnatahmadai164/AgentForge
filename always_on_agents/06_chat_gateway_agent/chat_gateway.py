import hashlib
import hmac
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from agentforge.api.ratelimit import SlidingWindowLimiter
from agentforge.errors import RateLimitExceeded
from agentforge.guardrails import Guard

SYSTEM = "You are a helpful assistant inside a chat app. Keep replies short, plain text, no markdown tables."

HELP = "Commands: /help shows this, /reset clears our conversation, /whoami shows your id."


@dataclass
class Incoming:
    channel: str
    user_id: str
    text: str


class Sender(Protocol):
    async def send(self, user_id: str, text: str) -> None: ...


class ChatGateway:
    """one brain for every chat app. transports only translate messages in and out"""

    def __init__(
        self,
        llm: BaseChatModel,
        guard: Guard | None = None,
        limiter: SlidingWindowLimiter | None = None,
        max_history: int = 12,
    ):
        self.llm = llm
        self.guard = guard or Guard()
        self.limiter = limiter or SlidingWindowLimiter(limit=10, window=60)
        self.max_history = max_history
        self.sessions: dict[str, list[BaseMessage]] = defaultdict(list)

    @staticmethod
    def key(msg: Incoming) -> str:
        return f"{msg.channel}:{msg.user_id}"

    async def handle(self, msg: Incoming) -> str:
        text = msg.text.strip()
        if not text:
            return ""
        if text.startswith("/"):
            return self._command(msg, text)
        try:
            self.limiter.check(self.key(msg))
        except RateLimitExceeded as exc:
            return f"You are sending messages too fast, try again in {int(exc.retry_after) + 1}s."
        checked = self.guard.check_input(text)
        if not checked.allowed:
            return "Sorry, I cannot help with that message."

        history = self.sessions[self.key(msg)]
        history.append(HumanMessage(content=checked.text))
        del history[: -self.max_history]
        # trimming can cut in the middle of an exchange, so start on a human turn
        while history and not isinstance(history[0], HumanMessage):
            history.pop(0)
        reply = await self.llm.ainvoke([SystemMessage(content=SYSTEM), *history])
        answer = self.guard.check_output(str(reply.content)).text
        history.append(AIMessage(content=answer))
        return answer

    def _command(self, msg: Incoming, text: str) -> str:
        cmd = text.split()[0].lower()
        if cmd in {"/start", "/help"}:
            return HELP
        if cmd == "/reset":
            self.sessions.pop(self.key(msg), None)
            return "Conversation cleared."
        if cmd == "/whoami":
            return f"{msg.channel} user {msg.user_id}"
        return "Unknown command. " + HELP


# transports


def parse_telegram(update: dict[str, Any]) -> Incoming | None:
    message = update.get("message") or {}
    text = message.get("text")
    chat = message.get("chat") or {}
    if not text or "id" not in chat or (message.get("from") or {}).get("is_bot"):
        return None
    return Incoming("telegram", str(chat["id"]), text)


def parse_slack(payload: dict[str, Any]) -> Incoming | None:
    event = payload.get("event") or {}
    # ignoring bot messages stops the bot from answering itself in a loop
    if event.get("type") != "message" or event.get("bot_id") or event.get("subtype") or not event.get("text"):
        return None
    return Incoming("slack", str(event.get("channel", "")), event["text"])


def verify_slack_signature(
    secret: str, timestamp: str, body: bytes, signature: str, now: float | None = None, tolerance: int = 300
) -> bool:
    now = time.time() if now is None else now
    try:
        if abs(now - int(timestamp)) > tolerance:
            return False  # replayed request
    except ValueError:
        return False
    base = b"v0:" + timestamp.encode() + b":" + body
    expected = "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def chunk_text(text: str, limit: int = 4000) -> list[str]:
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        cut = cut if cut > limit // 2 else limit
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return [*parts, text]


class TelegramSender:
    def __init__(self, token: str, client: httpx.AsyncClient | None = None):
        self.url = f"https://api.telegram.org/bot{token}/sendMessage"
        self.client = client or httpx.AsyncClient(timeout=10)

    async def send(self, user_id: str, text: str) -> None:
        for part in chunk_text(text, 4000):
            resp = await self.client.post(self.url, json={"chat_id": user_id, "text": part})
            resp.raise_for_status()


class SlackSender:
    def __init__(self, token: str, client: httpx.AsyncClient | None = None):
        self.token = token
        self.client = client or httpx.AsyncClient(timeout=10)

    async def send(self, user_id: str, text: str) -> None:
        resp = await self.client.post(
            "https://slack.com/api/chat.postMessage",
            headers={"Authorization": f"Bearer {self.token}"},
            json={"channel": user_id, "text": text},
        )
        resp.raise_for_status()

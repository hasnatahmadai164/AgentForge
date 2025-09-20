from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage

SUMMARY_PROMPT = (
    "Condense the conversation below into a short summary. Keep names, decisions and open "
    "questions. Existing summary (may be empty):\n{summary}\n\nNew messages:\n{lines}\n\nUpdated summary:"
)


@dataclass
class SummaryMemory:
    """rolling summary plus the most recent turns, keeps the prompt size flat"""

    llm: BaseChatModel
    keep_last: int = 6
    summary: str = ""
    recent: list[BaseMessage] = field(default_factory=list)

    def add(self, message: BaseMessage) -> None:
        self.recent.append(message)
        if len(self.recent) > self.keep_last * 2:
            self._compress()

    def _compress(self) -> None:
        overflow = self.recent[: -self.keep_last]
        self.recent = self.recent[-self.keep_last :]
        lines = "\n".join(f"{m.type}: {m.content}" for m in overflow)
        prompt = SUMMARY_PROMPT.format(summary=self.summary or "none", lines=lines)
        self.summary = str(self.llm.invoke(prompt).content).strip()

    def context(self) -> list[BaseMessage]:
        from langchain_core.messages import SystemMessage

        out: list[BaseMessage] = []
        if self.summary:
            out.append(SystemMessage(content=f"Conversation so far: {self.summary}"))
        return out + list(self.recent)

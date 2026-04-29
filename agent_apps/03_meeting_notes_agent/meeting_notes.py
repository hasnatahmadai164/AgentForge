"""Turn a meeting transcript into decisions and action items. Long transcripts are split, each part is
summarized on its own, and the results are merged. Owners must be people who actually spoke."""

import re
from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from agentforge.utils.structured import ask_structured

SYSTEM = (
    "You write meeting notes from a transcript. Reply with JSON only: "
    '{"summary": "2 to 4 sentences", "decisions": ["..."], '
    '"action_items": [{"owner": "name or unassigned", "task": "...", "due": "as said in the meeting or empty"}], '
    '"open_questions": ["..."]}. Only include what was said. Never invent owners or due dates.'
)
MERGE_SYSTEM = "Combine these partial meeting summaries into one summary of 2 to 4 sentences. Reply with the text only."
SPEAKER = re.compile(r"^\s*([A-Z][\w'.-]*(?: [A-Z][\w'.-]*)?)\s*:", re.M)


class ActionItem(BaseModel):
    owner: str = "unassigned"
    task: str = Field(min_length=3)
    due: str = ""


class Notes(BaseModel):
    summary: str = ""
    decisions: list[str] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


@dataclass
class MeetingResult:
    notes: Notes
    speakers: list[str]
    parts: int
    reassigned: list[str] = field(default_factory=list)


def speakers_in(transcript: str) -> list[str]:
    return sorted(set(SPEAKER.findall(transcript)))


def split_transcript(transcript: str, max_chars: int = 6000) -> list[str]:
    """cuts on line breaks so one speaker's turn is never split in half"""
    parts: list[str] = []
    current = ""
    for line in transcript.splitlines(keepends=True):
        if current and len(current) + len(line) > max_chars:
            parts.append(current)
            current = ""
        # a single huge line still has to fit, so cut it
        while len(line) > max_chars:
            parts.append(line[:max_chars])
            line = line[max_chars:]
        current += line
    if current.strip():
        parts.append(current)
    return parts


def _dedupe(items: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for it in items:
        seen.setdefault(" ".join(it.lower().split()), it.strip())
    return list(seen.values())


class MeetingNotesAgent:
    def __init__(self, llm: BaseChatModel, chunk_chars: int = 6000, email_tool: BaseTool | None = None):
        self.llm, self.chunk_chars, self.email_tool = llm, chunk_chars, email_tool

    def summarize(self, transcript: str) -> MeetingResult:
        speakers = speakers_in(transcript)
        pieces = split_transcript(transcript, self.chunk_chars)
        partial = [ask_structured(self.llm, SYSTEM, f"Transcript:\n{p}", Notes) for p in pieces]
        notes = Notes(
            summary=partial[0].summary if len(partial) == 1 else self._merge_summaries([p.summary for p in partial]),
            decisions=_dedupe([d for p in partial for d in p.decisions]),
            open_questions=_dedupe([q for p in partial for q in p.open_questions]),
        )
        reassigned: list[str] = []
        seen_tasks: set[str] = set()
        known = {s.lower() for s in speakers}
        for p in partial:
            for item in p.action_items:
                key = " ".join(item.task.lower().split())
                if key in seen_tasks:
                    continue
                seen_tasks.add(key)
                # a model sometimes names someone who only came up in conversation, so check the speaker list
                if item.owner.lower() not in known and item.owner != "unassigned":
                    reassigned.append(item.owner)
                    item = item.model_copy(update={"owner": "unassigned"})
                notes.action_items.append(item)
        return MeetingResult(notes, speakers, len(pieces), reassigned)

    def _merge_summaries(self, summaries: list[str]) -> str:
        joined = "\n".join(f"- {s}" for s in summaries if s)
        return str(self.llm.invoke([("system", MERGE_SYSTEM), ("human", joined)]).content).strip()

    def email_body(self, notes: Notes) -> str:
        lines = ["Hi all,", "", notes.summary, ""]
        if notes.decisions:
            lines += ["Decisions:", *[f"- {d}" for d in notes.decisions], ""]
        if notes.action_items:
            lines.append("Action items:")
            for a in notes.action_items:
                lines.append(f"- {a.owner}: {a.task}" + (f" (due {a.due})" if a.due else ""))
            lines.append("")
        if notes.open_questions:
            lines += ["Open questions:", *[f"- {q}" for q in notes.open_questions], ""]
        return "\n".join(lines).strip()

    def send_summary(self, notes: Notes, to: str, subject: str = "Meeting notes") -> str:
        if self.email_tool is None:
            return "no email tool configured"
        return str(self.email_tool.invoke({"to": to, "subject": subject, "body": self.email_body(notes)}))

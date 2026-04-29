from functools import lru_cache

from fastapi import APIRouter, Depends
from meeting_notes import MeetingNotesAgent
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.tools.comms import send_email_tool

router = APIRouter(prefix="/meetings", tags=["meeting-notes"])


class TranscriptIn(BaseModel):
    transcript: str = Field(min_length=20, max_length=200_000)
    email_to: str | None = Field(default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@lru_cache
def get_agent() -> MeetingNotesAgent:
    # the email tool is on dry run until you turn it off and list who it may write to
    return MeetingNotesAgent(get_llm(), email_tool=send_email_tool("notes@example.com", dry_run=True))


@router.post("/summarize")
def summarize(body: TranscriptIn, agent: MeetingNotesAgent = Depends(get_agent)) -> dict[str, object]:
    result = agent.summarize(body.transcript)
    out: dict[str, object] = {
        "notes": result.notes.model_dump(),
        "speakers": result.speakers,
        "parts": result.parts,
        "reassigned_owners": result.reassigned,
    }
    if body.email_to:
        out["email"] = agent.send_summary(result.notes, str(body.email_to))
    return out


app = create_app("Meeting Notes Agent", [router])

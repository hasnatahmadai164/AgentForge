from functools import lru_cache

from fastapi import APIRouter, Depends
from guardrails_service import GuardedChat
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/guard", tags=["guardrails"])


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


@lru_cache
def get_chat() -> GuardedChat:
    return GuardedChat(get_llm())


@router.post("/check")
def check(body: TextIn, chat: GuardedChat = Depends(get_chat)) -> dict[str, object]:
    ev = chat.check(body.text)
    return {"allowed": ev.allowed, "reasons": ev.reasons, "redactions": ev.redactions}


@router.post("/scrub")
def scrub(body: TextIn, chat: GuardedChat = Depends(get_chat)) -> dict[str, object]:
    text, notes = chat.scrub_output(body.text)
    return {"text": text, "redactions": notes}


@router.post("/chat")
def guarded(body: TextIn, chat: GuardedChat = Depends(get_chat)) -> dict[str, object]:
    return chat.chat(body.text)


@router.get("/audit")
def audit(limit: int = 50, chat: GuardedChat = Depends(get_chat)) -> list[dict[str, object]]:
    return [vars(e) for e in list(chat.audit)[-min(limit, 200) :]]


app = create_app("Guardrails Service", [router])

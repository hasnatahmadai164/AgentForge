from functools import lru_cache

from agent_service import AgentService
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/agent", tags=["agent-service"])


class ChatIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=64, pattern=r"^[\w\-.]+$")
    message: str = Field(min_length=1, max_length=8000)


@lru_cache
def get_service() -> AgentService:
    return AgentService(get_llm(), "sessions.db")


@router.post("/chat")
def chat(body: ChatIn, svc: AgentService = Depends(get_service)) -> dict[str, object]:
    return vars(svc.chat(body.session_id, body.message))


@router.post("/chat/stream")
def stream(body: ChatIn, svc: AgentService = Depends(get_service)) -> StreamingResponse:
    return StreamingResponse(svc.stream(body.session_id, body.message), media_type="text/event-stream")


@router.get("/sessions/{session_id}")
def session(session_id: str, svc: AgentService = Depends(get_service)) -> list[dict[str, str]]:
    msgs = svc.history(session_id).messages
    return [{"role": m.type, "content": str(m.content)} for m in msgs]


@router.delete("/sessions/{session_id}", status_code=204)
def reset(session_id: str, svc: AgentService = Depends(get_service)) -> None:
    hist = svc.history(session_id)
    if not hist.messages:
        raise HTTPException(status_code=404, detail="no such session")
    hist.clear()


# protected=True is the default, set AGENTFORGE_API_KEYS to turn on the x-api-key check
app = create_app("Production Agent Service", [router])

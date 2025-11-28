from functools import lru_cache

from chat_memory import MemoryChat
from fastapi import APIRouter, Depends

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat-memory"])


@lru_cache
def get_chat() -> MemoryChat:
    return MemoryChat(get_llm())


@router.post("/{session_id}", response_model=ChatResponse)
def talk(session_id: str, body: ChatRequest, chat: MemoryChat = Depends(get_chat)) -> ChatResponse:
    return ChatResponse(answer=chat.ask(session_id, body.message), session_id=session_id)


@router.get("/{session_id}/history")
def history(session_id: str, chat: MemoryChat = Depends(get_chat)) -> list[dict[str, str]]:
    return [{"role": m.type, "content": str(m.content)} for m in chat.history(session_id)]


@router.delete("/{session_id}", status_code=204)
def reset(session_id: str, chat: MemoryChat = Depends(get_chat)) -> None:
    chat.reset(session_id)


app = create_app("Chat With Memory", [router])

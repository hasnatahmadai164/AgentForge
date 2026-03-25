from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from memory_service import MemoryAssistant, MemoryStore
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm

router = APIRouter(prefix="/memory", tags=["memory"])


class ChatIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=64, pattern=r"^[\w\-.@]+$")
    message: str = Field(min_length=1, max_length=4000)


@lru_cache
def get_store() -> MemoryStore:
    return MemoryStore(get_embedder(), "memories.db")


@lru_cache
def get_assistant() -> MemoryAssistant:
    return MemoryAssistant(get_llm(), get_store())


@router.post("/chat")
def chat(body: ChatIn, bot: MemoryAssistant = Depends(get_assistant)) -> dict[str, object]:
    return bot.chat(body.user_id, body.message)


@router.get("/{user_id}")
def list_memories(user_id: str, store: MemoryStore = Depends(get_store)) -> list[dict[str, object]]:
    return [{"id": m.id, "text": m.text} for m in store.all(user_id)]


@router.delete("/{user_id}/{memory_id}", status_code=204)
def forget(user_id: str, memory_id: str, store: MemoryStore = Depends(get_store)) -> None:
    if not store.forget(user_id, memory_id):
        raise HTTPException(status_code=404, detail="memory not found")


@router.delete("/{user_id}")
def forget_all(user_id: str, store: MemoryStore = Depends(get_store)) -> dict[str, int]:
    return {"deleted": store.forget_all(user_id)}


app = create_app("Long Term Memory", [router])

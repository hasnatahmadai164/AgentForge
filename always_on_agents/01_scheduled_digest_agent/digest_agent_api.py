import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from digest_agent import DigestAgent, MemoryBuffer, file_sink
from fastapi import APIRouter, Depends, FastAPI
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.config import get_settings

router = APIRouter(prefix="/digest", tags=["digest"])


class Push(BaseModel):
    items: list[str] = Field(min_length=1, max_length=100)


@lru_cache
def get_buffer() -> MemoryBuffer:
    return MemoryBuffer()


@lru_cache
def get_agent() -> DigestAgent:
    out = get_settings().data_dir / "digests.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    return DigestAgent(get_llm(), get_buffer().drain, [file_sink(out)], interval=300)


@router.post("/items", status_code=202)
def push(body: Push, buffer: MemoryBuffer = Depends(get_buffer)) -> dict[str, int]:
    buffer.push(*body.items)
    return {"queued": len(buffer.items)}


@router.post("/run-now")
async def run_now(agent: DigestAgent = Depends(get_agent)) -> dict:
    return {"digest": await agent.run_once()}


@router.get("/stats")
def stats(agent: DigestAgent = Depends(get_agent)) -> dict:
    return vars(agent.stats)


@asynccontextmanager
async def background_loop(_: FastAPI) -> AsyncIterator[None]:
    agent = get_agent()
    task = asyncio.create_task(agent.run_forever())
    try:
        yield
    finally:
        agent.stop()
        task.cancel()


app = create_app("Scheduled Digest Agent", [router], lifespans=[background_loop])

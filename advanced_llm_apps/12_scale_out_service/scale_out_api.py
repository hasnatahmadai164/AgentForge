import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import APIRouter, Depends, FastAPI
from pydantic import BaseModel, Field
from scale_out import ScaleOutService

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.config import get_settings

router = APIRouter(prefix="/scale", tags=["scale-out"])


class DocIn(BaseModel):
    source: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=200_000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    source: str | None = Field(default=None, max_length=200)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@lru_cache
def get_service() -> ScaleOutService:
    return ScaleOutService(get_llm(), get_embedder())


@router.post("/documents", status_code=202)
def add_document(body: DocIn, svc: ScaleOutService = Depends(get_service)) -> dict[str, str]:
    return {"job_id": svc.enqueue_ingest(body.source, body.text)}


@router.post("/ask")
def ask(body: AskIn, svc: ScaleOutService = Depends(get_service)) -> dict[str, object]:
    return vars(svc.ask(body.question, body.source))


@router.post("/chat/{session_id}")
def chat(session_id: str, body: ChatIn, svc: ScaleOutService = Depends(get_service)) -> dict[str, str]:
    return {"reply": svc.chat(session_id, body.message)}


@router.get("/stats")
def stats(svc: ScaleOutService = Depends(get_service)) -> dict[str, object]:
    return svc.stats()


@asynccontextmanager
async def worker(_: FastAPI) -> AsyncIterator[None]:
    """every replica can run this loop, the queue makes sure each job goes to one of them"""
    task: asyncio.Task[None] | None = None
    if get_settings().environment != "test":

        async def loop() -> None:
            svc = get_service()
            while True:
                busy = await asyncio.to_thread(svc.work_once)
                if not busy:
                    await asyncio.sleep(1.0)

        task = asyncio.create_task(loop())
    try:
        yield
    finally:
        if task:
            task.cancel()


app = create_app("Scale Out Service", [router], lifespans=[worker])

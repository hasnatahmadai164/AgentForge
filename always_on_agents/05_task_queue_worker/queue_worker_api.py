from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from queue_worker import JobStore, Worker, summarize_handler

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.config import get_settings

router = APIRouter(prefix="/jobs", tags=["jobs"])


class NewJob(BaseModel):
    kind: str = "summarize"
    text: str = Field(min_length=1, max_length=50_000)
    max_attempts: int = Field(default=3, ge=1, le=10)


@lru_cache
def get_store() -> JobStore:
    path = get_settings().data_dir
    path.mkdir(parents=True, exist_ok=True)
    return JobStore(str(path / "jobs.db"))


@lru_cache
def get_worker() -> Worker:
    return Worker(get_store(), {"summarize": summarize_handler(get_llm())})


@router.post("", status_code=202)
def enqueue(body: NewJob, store: JobStore = Depends(get_store)) -> dict[str, int]:
    return {"job_id": store.enqueue(body.kind, {"text": body.text}, body.max_attempts)}


@router.get("/dead")
def dead(store: JobStore = Depends(get_store)) -> list[dict]:
    return [vars(j) for j in store.by_status("dead")]


@router.get("/{job_id}")
def job(job_id: int, store: JobStore = Depends(get_store)) -> dict:
    found = store.get(job_id)
    if found is None:
        raise HTTPException(404, "no such job")
    return vars(found)


@router.post("/{job_id}/retry")
def retry(job_id: int, store: JobStore = Depends(get_store)) -> dict[str, bool]:
    return {"requeued": store.requeue_dead(job_id)}


@asynccontextmanager
async def run_worker(_: FastAPI) -> AsyncIterator[None]:
    worker = get_worker()
    get_store().recover_stuck(older_than=300)
    worker.start()
    try:
        yield
    finally:
        await worker.stop()


app = create_app("Task Queue Worker", [router], lifespans=[run_worker])

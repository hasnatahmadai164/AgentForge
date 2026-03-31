import json
import tempfile
from functools import lru_cache
from pathlib import Path

from batch_pipeline import BatchReport, llm_processor, run_batch
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.utils.ids import new_id

router = APIRouter(prefix="/batch", tags=["batch"])


class Item(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=20000)


class JobIn(BaseModel):
    instruction: str = Field(min_length=3, max_length=2000)
    items: list[Item] = Field(min_length=1, max_length=500)
    concurrency: int = Field(default=5, ge=1, le=20)


class Jobs:
    def __init__(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="batch_"))
        self.reports: dict[str, BatchReport | None] = {}

    def out(self, job_id: str) -> Path:
        return self.dir / f"{job_id}.out.jsonl"


@lru_cache
def get_jobs() -> Jobs:
    return Jobs()


async def execute(jobs: Jobs, job_id: str, body: JobIn) -> None:
    src = jobs.dir / f"{job_id}.in.jsonl"
    src.write_text("\n".join(i.model_dump_json() for i in body.items), encoding="utf-8")
    proc = llm_processor(get_llm(), body.instruction)
    jobs.reports[job_id] = await run_batch(src, jobs.out(job_id), proc, body.concurrency)


@router.post("/jobs", status_code=202)
async def submit(body: JobIn, tasks: BackgroundTasks, jobs: Jobs = Depends(get_jobs)) -> dict[str, str]:
    ids = [i.id for i in body.items]
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="item ids must be unique")
    job_id = new_id("job_")
    jobs.reports[job_id] = None
    tasks.add_task(execute, jobs, job_id, body)
    return {"job_id": job_id}


@router.get("/jobs/{job_id}")
async def status(job_id: str, jobs: Jobs = Depends(get_jobs)) -> dict[str, object]:
    if job_id not in jobs.reports:
        raise HTTPException(status_code=404, detail="unknown job")
    report = jobs.reports[job_id]
    if report is None:
        return {"state": "running"}
    out = jobs.out(job_id)
    results = out.read_text(encoding="utf-8").splitlines() if out.exists() else []
    return {"state": "finished", "report": vars(report), "results": [json.loads(r) for r in results]}


app = create_app("Batch Pipeline", [router])

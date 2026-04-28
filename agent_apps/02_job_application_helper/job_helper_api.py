from functools import lru_cache

from fastapi import APIRouter, Depends
from job_helper import JobHelper
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/jobs", tags=["job-helper"])


class ApplyIn(BaseModel):
    resume: str = Field(min_length=50, max_length=20_000)
    job_post: str = Field(min_length=50, max_length=20_000)


@lru_cache
def get_helper() -> JobHelper:
    return JobHelper(get_llm())


@router.post("/prepare")
def prepare(body: ApplyIn, helper: JobHelper = Depends(get_helper)) -> dict[str, object]:
    app_ = helper.prepare(body.resume, body.job_post)
    return {
        "match_score": app_.match.score,
        "matched": app_.match.matched,
        "missing": app_.match.missing,
        "summary": app_.draft.summary,
        "cover_letter": app_.draft.cover_letter,
        "talking_points": app_.draft.talking_points,
        "unsupported_numbers": app_.unsupported_numbers,
    }


app = create_app("Job Application Helper", [router])

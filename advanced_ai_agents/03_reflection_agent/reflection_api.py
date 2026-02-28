from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from reflection import ReflectionAgent

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/reflect", tags=["reflection"])


class Task(BaseModel):
    task: str = Field(min_length=5, max_length=2000)
    threshold: int = Field(default=8, ge=1, le=10)
    max_rounds: int = Field(default=3, ge=1, le=6)


@lru_cache
def get_llm_cached():
    return get_llm()


@router.post("/run")
def run(body: Task, llm=Depends(get_llm_cached)) -> dict:
    agent = ReflectionAgent(llm, threshold=body.threshold, max_rounds=body.max_rounds)
    return agent.run(body.task)


app = create_app("Reflection Agent", [router])

from functools import lru_cache

from code_agent import CodeAgent
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/code", tags=["code-interpreter"])


class Task(BaseModel):
    task: str = Field(min_length=5, max_length=2000)


class Snippet(BaseModel):
    code: str = Field(min_length=1, max_length=10_000)


@lru_cache
def get_agent() -> CodeAgent:
    return CodeAgent(get_llm())


@router.post("/solve")
def solve(body: Task, agent: CodeAgent = Depends(get_agent)) -> dict:
    return agent.run(body.task)


@router.post("/run")
def run_snippet(body: Snippet, agent: CodeAgent = Depends(get_agent)) -> dict:
    result = agent.sandbox.run(body.code)
    return {"ok": result.ok, "output": result.output, "error": result.error, "timed_out": result.timed_out}


app = create_app("Code Interpreter Agent", [router])

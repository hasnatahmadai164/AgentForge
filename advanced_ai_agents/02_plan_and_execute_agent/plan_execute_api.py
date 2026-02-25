from functools import lru_cache

from fastapi import APIRouter, Depends
from plan_execute import PlanExecuteAgent
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/plan", tags=["plan-and-execute"])


class Objective(BaseModel):
    objective: str = Field(min_length=5, max_length=2000)


@lru_cache
def get_agent() -> PlanExecuteAgent:
    return PlanExecuteAgent(get_llm())


@router.post("/run")
def run(body: Objective, agent: PlanExecuteAgent = Depends(get_agent)) -> dict:
    return agent.run(body.objective)


app = create_app("Plan and Execute Agent", [router])

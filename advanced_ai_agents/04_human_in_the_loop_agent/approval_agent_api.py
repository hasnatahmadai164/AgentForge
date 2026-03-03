from functools import lru_cache

from approval_agent import ApprovalAgent
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest

router = APIRouter(prefix="/runs", tags=["human-in-the-loop"])


class Decision(BaseModel):
    approve: bool
    reason: str = Field(default="", max_length=500)
    edited_args: dict | None = None


@lru_cache
def get_agent() -> ApprovalAgent:
    return ApprovalAgent(get_llm())


@router.post("")
def start(body: ChatRequest, agent: ApprovalAgent = Depends(get_agent)) -> dict:
    return agent.start(body.message)


@router.post("/{run_id}/decision")
def decide(run_id: str, body: Decision, agent: ApprovalAgent = Depends(get_agent)) -> dict:
    try:
        return agent.decide(run_id, body.approve, body.reason, body.edited_args)
    except KeyError:
        raise HTTPException(404, "run is not waiting for a decision") from None


app = create_app("Human In The Loop Agent", [router])

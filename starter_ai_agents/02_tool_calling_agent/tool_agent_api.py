from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from tool_agent import ToolAgent

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest

router = APIRouter(prefix="/agent", tags=["tool-agent"])


class StepOut(BaseModel):
    tool: str
    args: dict
    result: str


class AgentOut(BaseModel):
    answer: str
    steps: list[StepOut]


@lru_cache
def get_agent() -> ToolAgent:
    return ToolAgent(get_llm())


@router.post("/ask", response_model=AgentOut)
def ask(body: ChatRequest, agent: ToolAgent = Depends(get_agent)) -> AgentOut:
    run = agent.ask(body.message, thread_id=body.session_id or "default")
    return AgentOut(answer=run.answer, steps=[StepOut(tool=s.tool, args=s.args, result=s.result) for s in run.steps])


app = create_app("Tool Calling Agent", [router])

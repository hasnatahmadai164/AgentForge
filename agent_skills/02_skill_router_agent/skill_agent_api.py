from functools import lru_cache

from fastapi import APIRouter, Depends
from skill_agent import SkillAgent
from skill_loader import SkillRegistry

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/skill-agent", tags=["skill-agent"])


@lru_cache
def get_agent() -> SkillAgent:
    return SkillAgent(get_llm(), SkillRegistry.discover())


@router.post("/ask", response_model=ChatResponse)
def ask(body: ChatRequest, agent: SkillAgent = Depends(get_agent)) -> ChatResponse:
    return ChatResponse(answer=agent.ask(body.message), session_id=body.session_id)


@router.get("/catalog")
def catalog(agent: SkillAgent = Depends(get_agent)) -> list[str]:
    return agent.registry.names()


app = create_app("Skill Router Agent", [router])

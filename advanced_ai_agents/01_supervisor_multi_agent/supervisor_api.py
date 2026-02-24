from functools import lru_cache

from fastapi import APIRouter, Depends
from supervisor import SupervisorTeam

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest

router = APIRouter(prefix="/team", tags=["supervisor"])


@lru_cache
def get_team() -> SupervisorTeam:
    return SupervisorTeam(get_llm())


@router.post("/run")
def run(body: ChatRequest, team: SupervisorTeam = Depends(get_team)) -> dict:
    return team.run(body.message)


@router.get("/members")
def members(team: SupervisorTeam = Depends(get_team)) -> list[dict[str, str]]:
    return [{"name": w.name, "role": w.role} for w in team.team.values()]


app = create_app("Supervisor Multi Agent", [router])

from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from skill_loader import SkillError, SkillRegistry

from agentforge.api import create_app

router = APIRouter(prefix="/skills", tags=["skills"])


@lru_cache
def get_registry() -> SkillRegistry:
    return SkillRegistry.discover()


@router.get("")
def list_skills(registry: SkillRegistry = Depends(get_registry)) -> dict:
    return {"skills": [s.summary() for s in registry.skills.values()], "errors": registry.errors}


@router.get("/search")
def search(q: str, registry: SkillRegistry = Depends(get_registry)) -> list[str]:
    return [s.name for s in registry.search(q)]


@router.get("/{name}")
def get_skill(name: str, registry: SkillRegistry = Depends(get_registry)) -> dict:
    try:
        skill = registry.get(name)
    except SkillError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {**skill.summary(), "body": skill.body}


app = create_app("Skill Loader", [router])

from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from skill_loader import SkillError, SkillRegistry
from skill_runner import ScriptRunner

from agentforge.api import create_app

router = APIRouter(prefix="/runner", tags=["skill-runner"])


class RunRequest(BaseModel):
    skill: str
    script: str
    args: list[str] = Field(default_factory=list, max_length=10)
    stdin: str = Field(default="", max_length=200_000)


@lru_cache
def get_runner() -> ScriptRunner:
    return ScriptRunner(SkillRegistry.discover())


@router.post("/run")
def run(body: RunRequest, runner: ScriptRunner = Depends(get_runner)) -> dict:
    try:
        result = runner.run(body.skill, body.script, body.args, body.stdin)
    except SkillError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {
        "ok": result.ok,
        "exit_code": result.exit_code,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "timed_out": result.timed_out,
    }


app = create_app("Skill Script Runner", [router])

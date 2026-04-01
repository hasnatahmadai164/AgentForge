from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from prompt_registry import PromptError, PromptRegistry
from pydantic import BaseModel, Field

from agentforge.api import create_app

router = APIRouter(prefix="/prompts", tags=["prompt-registry"])


class PublishIn(BaseModel):
    template: str = Field(min_length=1, max_length=20000)
    note: str = Field(default="", max_length=300)
    activate: bool = True


class RenderIn(BaseModel):
    variables: dict[str, str] = {}
    user_key: str | None = None


class ExperimentIn(BaseModel):
    version_a: int
    version_b: int
    split_b: float = Field(default=0.5, gt=0, lt=1)


class OutcomeIn(BaseModel):
    version: int
    success: bool


@lru_cache
def get_registry() -> PromptRegistry:
    return PromptRegistry("prompts.db")


def fail(exc: PromptError, status: int = 404) -> HTTPException:
    return HTTPException(status_code=status, detail=str(exc))


@router.get("")
def names(reg: PromptRegistry = Depends(get_registry)) -> list[str]:
    return reg.names()


@router.put("/{name}")
def publish(name: str, body: PublishIn, reg: PromptRegistry = Depends(get_registry)) -> dict[str, object]:
    try:
        v = reg.publish(name, body.template, body.note, body.activate)
    except PromptError as exc:
        raise fail(exc, 422) from exc
    return {"name": v.name, "version": v.version, "variables": v.variables}


@router.get("/{name}/history")
def history(name: str, reg: PromptRegistry = Depends(get_registry)) -> list[dict[str, object]]:
    return [{"version": v.version, "note": v.note, "variables": v.variables} for v in reg.history(name)]


@router.post("/{name}/render")
def render(name: str, body: RenderIn, reg: PromptRegistry = Depends(get_registry)) -> dict[str, object]:
    try:
        v = reg.assign(name, body.user_key) if body.user_key else reg.get(name)
        return {"version": v.version, "text": v.render(**body.variables)}
    except PromptError as exc:
        raise fail(exc, 422 if "missing" in str(exc) else 404) from exc


@router.post("/{name}/rollback/{version}")
def rollback(name: str, version: int, reg: PromptRegistry = Depends(get_registry)) -> dict[str, int]:
    try:
        return {"active": reg.rollback(name, version).version}
    except PromptError as exc:
        raise fail(exc) from exc


@router.post("/{name}/experiment")
def experiment(name: str, body: ExperimentIn, reg: PromptRegistry = Depends(get_registry)) -> dict[str, str]:
    try:
        reg.start_experiment(name, body.version_a, body.version_b, body.split_b)
    except PromptError as exc:
        raise fail(exc, 422) from exc
    return {"status": "running"}


@router.post("/{name}/outcome", status_code=204)
def outcome(name: str, body: OutcomeIn, reg: PromptRegistry = Depends(get_registry)) -> None:
    reg.record(name, body.version, body.success)


@router.get("/{name}/results")
def results(name: str, reg: PromptRegistry = Depends(get_registry)) -> dict[int, dict[str, float | int]]:
    return reg.results(name)


app = create_app("Prompt Registry", [router])

from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from toolbox_agent import Toolbox

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.errors import ToolExecutionError

router = APIRouter(prefix="/toolbox", tags=["toolbox"])


class RunIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    tools: list[str] | None = Field(default=None, max_length=30)


@lru_cache
def get_toolbox() -> Toolbox:
    return Toolbox(get_llm())


@router.get("/tools")
def tools(box: Toolbox = Depends(get_toolbox)) -> list[dict[str, str]]:
    return box.available()


@router.post("/run")
def run(body: RunIn, box: Toolbox = Depends(get_toolbox)) -> dict[str, object]:
    try:
        return vars(box.run(body.message, body.tools))
    except ToolExecutionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


app = create_app("Toolbox Agent", [router])

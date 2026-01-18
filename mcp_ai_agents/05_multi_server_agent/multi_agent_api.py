import os
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Depends
from multi_agent import NOTES_SERVER, SQL_SERVER, MultiServerAgent, ServerSpec
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/multi", tags=["multi-server-agent"])


class AskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    # in a real service the role comes from the authenticated user, never from the request body
    role: Literal["reader", "editor", "admin"] = "reader"


@lru_cache
def get_agent() -> MultiServerAgent:
    specs = [
        ServerSpec("notes", NOTES_SERVER, {**os.environ, "NOTES_FILE": os.environ.get("NOTES_FILE", "notes.json")}),
        ServerSpec("sql", SQL_SERVER, {**os.environ, "SQL_DB": os.environ.get("SQL_DB", "demo.db")}),
    ]
    return MultiServerAgent(get_llm(), specs)


@router.get("/tools")
async def tools(
    role: Literal["reader", "editor", "admin"] = "reader", agent: MultiServerAgent = Depends(get_agent)
) -> list[str]:
    return [t.name for t in await agent.tools_for(role)]


@router.post("/ask")
async def ask(body: AskRequest, agent: MultiServerAgent = Depends(get_agent)) -> dict[str, str]:
    return {"answer": await agent.ask(body.message, body.role), "role": body.role}


app = create_app("Multi Server MCP Agent", [router])

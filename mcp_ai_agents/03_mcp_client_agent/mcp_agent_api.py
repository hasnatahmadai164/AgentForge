import os
from functools import lru_cache

from fastapi import APIRouter, Depends
from mcp_agent import NOTES_SERVER, McpAgent, stdio_server

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/mcp-agent", tags=["mcp-agent"])


@lru_cache
def get_agent() -> McpAgent:
    env = {**os.environ, "NOTES_FILE": os.environ.get("NOTES_FILE", "notes.json")}
    return McpAgent(get_llm(), {"notes": stdio_server(NOTES_SERVER, env)})


@router.get("/tools")
async def tools(agent: McpAgent = Depends(get_agent)) -> list[str]:
    return await agent.tool_names()


@router.post("/ask", response_model=ChatResponse)
async def ask(body: ChatRequest, agent: McpAgent = Depends(get_agent)) -> ChatResponse:
    return ChatResponse(answer=await agent.ask(body.message), session_id=body.session_id)


app = create_app("MCP Client Agent", [router])

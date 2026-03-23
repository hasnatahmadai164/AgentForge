import os
from functools import lru_cache

from a2a_network import A2AClient, A2AServer, Orchestrator, build_card, llm_handler, math_handler
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.auth import require_api_key
from agentforge.api.deps import get_llm
from agentforge.api.ratelimit import rate_limited

BASE = os.environ.get("A2A_PUBLIC_URL", "http://localhost:8000")


@lru_cache
def get_servers() -> dict[str, A2AServer]:
    llm = get_llm()
    return {
        "math": A2AServer(
            build_card(
                "Math Agent",
                "Solves arithmetic problems with a calculator.",
                f"{BASE}/agents/math/",
                [("calc", "Calculate", "Exact arithmetic")],
            ),
            math_handler(llm),
        ),
        "writer": A2AServer(
            build_card(
                "Writer Agent",
                "Writes and edits short texts.",
                f"{BASE}/agents/writer/",
                [("write", "Write", "Drafts emails, summaries and rewrites")],
            ),
            llm_handler(llm, "You are a careful writer. Keep answers short and plain."),
        ),
    }


def agent_router(key: str) -> APIRouter:
    """the card is public so other agents can find this one, the rpc endpoint needs the api key and the rate limit"""
    router = APIRouter(prefix=f"/agents/{key}")

    @router.get("/.well-known/agent-card.json")
    def card(servers: dict[str, A2AServer] = Depends(get_servers)) -> dict[str, object]:
        return servers[key].card_json()

    @router.post("/", dependencies=[Depends(require_api_key), Depends(rate_limited)])
    async def rpc(request: Request, servers: dict[str, A2AServer] = Depends(get_servers)) -> JSONResponse:
        # json-rpc reports errors in the body, so the http status stays 200 for protocol level problems
        return JSONResponse(servers[key].handle_raw(await request.body()))

    return router


class AskIn(BaseModel):
    request: str = Field(min_length=1, max_length=4000)


def get_orchestrator() -> Orchestrator:
    urls = [
        u.strip()
        for u in os.environ.get("A2A_REMOTE_AGENTS", f"{BASE}/agents/math,{BASE}/agents/writer").split(",")
        if u.strip()
    ]
    key = os.environ.get("A2A_REMOTE_API_KEY")
    return Orchestrator(get_llm(), [A2AClient(u, api_key=key) for u in urls])


router = APIRouter(prefix="/orchestrate", tags=["a2a"])


@router.post("")
def orchestrate(body: AskIn, orch: Orchestrator = Depends(get_orchestrator)) -> dict[str, object]:
    return vars(orch.handle(body.request))


app = create_app("A2A Agent Network", [router], protected=True)
app.include_router(agent_router("math"), tags=["a2a-math"])
app.include_router(agent_router("writer"), tags=["a2a-writer"])

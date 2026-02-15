import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from webhook_agent import WebhookAgent, parse_event, verify_signature

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@lru_cache
def get_agent() -> WebhookAgent:
    return WebhookAgent(get_llm())


def get_secret() -> str:
    secret = os.environ.get("WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(503, "WEBHOOK_SECRET is not configured")
    return secret


@router.post("/events", status_code=202)
async def receive(
    request: Request, agent: WebhookAgent = Depends(get_agent), secret: str = Depends(get_secret)
) -> dict:
    body = await request.body()
    if not verify_signature(secret, body, request.headers.get("x-signature")):
        raise HTTPException(401, "bad signature")
    try:
        event = parse_event(dict(request.headers), body)
    except ValueError as exc:
        raise HTTPException(400, "body is not valid json") from exc
    try:
        fresh = agent.submit(event)
    except asyncio.QueueFull as exc:
        # tell the sender to retry later instead of silently dropping the event
        raise HTTPException(503, "queue is full", headers={"Retry-After": "30"}) from exc
    return {"event_id": event.id, "accepted": fresh, "duplicate": not fresh}


@router.get("/events/{event_id}")
def outcome(event_id: str, agent: WebhookAgent = Depends(get_agent)) -> dict:
    result = agent.outcomes.get(event_id)
    if result is None:
        raise HTTPException(404, "no result yet")
    return {"event_id": result.event_id, "status": result.status, "detail": result.detail}


@asynccontextmanager
async def workers(_: FastAPI) -> AsyncIterator[None]:
    agent = get_agent()
    agent.start()
    try:
        yield
    finally:
        await agent.stop()


app = create_app("Webhook Event Agent", [router], protected=False, lifespans=[workers])

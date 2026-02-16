import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

import httpx
from fastapi import APIRouter, Depends, FastAPI
from monitor_agent import Alert, MonitorAgent, Target, http_probe

from agentforge.api import create_app
from agentforge.api.deps import get_llm

log = logging.getLogger("agentforge.monitor")
router = APIRouter(prefix="/monitor", tags=["monitor"])
recent_alerts: list[Alert] = []


async def log_alerter(alert: Alert) -> None:
    recent_alerts.append(alert)
    del recent_alerts[:-50]
    log.warning("ALERT %s %s: %s", alert.kind, alert.target, alert.message)


def targets_from_env() -> list[Target]:
    # MONITOR_TARGETS="api=https://example.com/health,site=https://example.com"
    raw = os.environ.get("MONITOR_TARGETS", "self=http://127.0.0.1:8000/healthz")
    pairs = (item.split("=", 1) for item in raw.split(",") if "=" in item)
    return [Target(name.strip(), url.strip()) for name, url in pairs]


@lru_cache
def get_agent() -> MonitorAgent:
    client = httpx.AsyncClient(follow_redirects=False)
    return MonitorAgent(get_llm(), targets_from_env(), http_probe(client), log_alerter)


@router.get("/status")
def status(agent: MonitorAgent = Depends(get_agent)) -> dict:
    return agent.snapshot()


@router.get("/alerts")
def alerts() -> list[dict]:
    return [vars(a) for a in recent_alerts]


@router.post("/tick")
async def tick(agent: MonitorAgent = Depends(get_agent)) -> list[dict]:
    return [vars(a) for a in await agent.tick()]


@asynccontextmanager
async def loop(_: FastAPI) -> AsyncIterator[None]:
    agent = get_agent()
    interval = float(os.environ.get("MONITOR_INTERVAL", "30"))

    async def run() -> None:
        while True:
            await agent.tick()
            await asyncio.sleep(interval)

    task = asyncio.create_task(run())
    try:
        yield
    finally:
        task.cancel()


app = create_app("Monitoring Agent", [router], lifespans=[loop])

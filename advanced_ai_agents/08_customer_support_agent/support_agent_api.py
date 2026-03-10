from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from support_agent import SupportAgent, load_kb

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/support", tags=["customer-support"])

ORDERS = {
    "A100": {"status": "shipped", "carrier": "DHL", "total": 59.0},
    "B200": {"status": "processing", "total": 240.0},
}


class Message(BaseModel):
    message: str = Field(min_length=3, max_length=4000)


@lru_cache
def get_agent() -> SupportAgent:
    return SupportAgent(get_llm(), load_kb(), ORDERS)


@router.post("/message")
def message(body: Message, agent: SupportAgent = Depends(get_agent)) -> dict:
    return agent.handle(body.message)


@router.get("/tickets")
def tickets(agent: SupportAgent = Depends(get_agent)) -> list[dict]:
    return [vars(t) for t in agent.tickets.tickets]


app = create_app("Customer Support Agent", [router])

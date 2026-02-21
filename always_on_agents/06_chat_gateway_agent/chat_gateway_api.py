import os
import secrets
from functools import lru_cache

from chat_gateway import (
    ChatGateway,
    Incoming,
    Sender,
    SlackSender,
    TelegramSender,
    parse_slack,
    parse_telegram,
    verify_slack_signature,
)
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/gateway", tags=["chat-gateway"])


@lru_cache
def get_gateway() -> ChatGateway:
    return ChatGateway(get_llm())


@lru_cache
def get_senders() -> dict[str, Sender]:
    senders: dict[str, Sender] = {}
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        senders["telegram"] = TelegramSender(os.environ["TELEGRAM_BOT_TOKEN"])
    if os.environ.get("SLACK_BOT_TOKEN"):
        senders["slack"] = SlackSender(os.environ["SLACK_BOT_TOKEN"])
    return senders


async def reply(gateway: ChatGateway, senders: dict[str, Sender], msg: Incoming) -> None:
    answer = await gateway.handle(msg)
    sender = senders.get(msg.channel)
    if answer and sender:
        await sender.send(msg.user_id, answer)


@router.post("/telegram")
async def telegram(
    request: Request,
    background: BackgroundTasks,
    gateway: ChatGateway = Depends(get_gateway),
    senders: dict[str, Sender] = Depends(get_senders),
) -> dict[str, bool]:
    expected = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
    supplied = request.headers.get("x-telegram-bot-api-secret-token", "")
    if not expected or not secrets.compare_digest(supplied, expected):
        raise HTTPException(401, "bad secret token")
    msg = parse_telegram(await request.json())
    if msg:
        # answer after returning, telegram retries slow webhooks
        background.add_task(reply, gateway, senders, msg)
    return {"ok": True}


@router.post("/slack")
async def slack(
    request: Request,
    background: BackgroundTasks,
    gateway: ChatGateway = Depends(get_gateway),
    senders: dict[str, Sender] = Depends(get_senders),
) -> dict:
    body = await request.body()
    secret = os.environ.get("SLACK_SIGNING_SECRET", "")
    ts, sig = request.headers.get("x-slack-request-timestamp", ""), request.headers.get("x-slack-signature", "")
    if not secret or not verify_slack_signature(secret, ts, body, sig):
        raise HTTPException(401, "bad signature")
    payload = await request.json()
    if payload.get("type") == "url_verification":
        return {"challenge": payload["challenge"]}
    msg = parse_slack(payload)
    if msg:
        background.add_task(reply, gateway, senders, msg)
    return {"ok": True}


app = create_app("Chat Gateway Agent", [router], protected=False)

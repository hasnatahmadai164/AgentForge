import os
from functools import lru_cache

from email_triage import EmailTriageAgent, ImapMailbox, SeenStore
from fastapi import APIRouter, Depends, HTTPException

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/triage", tags=["email-triage"])


@lru_cache
def get_agent() -> EmailTriageAgent:
    host, user, password = (os.environ.get(k) for k in ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD"))
    if not (host and user and password):
        raise HTTPException(503, "set IMAP_HOST, IMAP_USER and IMAP_PASSWORD")
    return EmailTriageAgent(get_llm(), ImapMailbox(host, user, password), SeenStore("triage_seen.db"))


@router.post("/run")
def run(limit: int = 20, agent: EmailTriageAgent = Depends(get_agent)) -> list[dict]:
    return [
        {
            "uid": r.mail.uid,
            "from": r.mail.sender,
            "subject": r.mail.subject,
            **r.triage.model_dump(),
        }
        for r in agent.process(min(max(limit, 1), 50))
    ]


app = create_app("Email Triage Agent", [router])

import email
import imaplib
import sqlite3
from dataclasses import dataclass
from email.header import decode_header, make_header
from email.message import Message
from pathlib import Path
from typing import Literal, Protocol

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, Field

from agentforge.guardrails.pii import redact_pii
from agentforge.utils.json_utils import extract_json

Category = Literal["urgent", "action", "fyi", "newsletter", "spam"]

TRIAGE = """You triage email for a busy person. Classify the message below.
Reply with json only: {{"category": "urgent|action|fyi|newsletter|spam", "summary": "one sentence", "reply_needed": true|false, "draft_reply": "short polite draft or empty string"}}

From: {sender}
Subject: {subject}

{body}"""


@dataclass
class Mail:
    uid: str
    sender: str
    subject: str
    body: str


class Triage(BaseModel):
    category: Category
    summary: str = Field(max_length=300)
    reply_needed: bool = False
    draft_reply: str = ""


class Mailbox(Protocol):
    def fetch_unseen(self, limit: int) -> list[Mail]: ...


class ImapMailbox:
    """read only on purpose: the agent can look and draft, but it never sends or deletes anything"""

    def __init__(self, host: str, user: str, password: str, folder: str = "INBOX"):
        self.host, self.user, self.password, self.folder = host, user, password, folder

    def fetch_unseen(self, limit: int = 20) -> list[Mail]:
        out: list[Mail] = []
        with imaplib.IMAP4_SSL(self.host) as conn:
            conn.login(self.user, self.password)
            conn.select(self.folder, readonly=True)
            _, data = conn.uid("search", None, "UNSEEN")
            for uid in data[0].split()[-limit:]:
                _, parts = conn.uid("fetch", uid, "(BODY.PEEK[])")
                out.append(parse_message(uid.decode(), parts[0][1]))
        return out


def _text_of(msg: Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return _text_of(part)
        return ""
    payload = msg.get_payload(decode=True)
    return payload.decode(msg.get_content_charset() or "utf-8", errors="replace") if payload else ""


def parse_message(uid: str, raw: bytes) -> Mail:
    msg = email.message_from_bytes(raw)
    subject = str(make_header(decode_header(msg.get("Subject", ""))))
    return Mail(uid, msg.get("From", ""), subject, _text_of(msg).strip())


class SeenStore:
    """remembers processed message ids so a restart never triages the same mail twice"""

    def __init__(self, path: str | Path = ":memory:"):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.execute("create table if not exists seen (uid text primary key, category text)")

    def seen(self, uid: str) -> bool:
        return self.conn.execute("select 1 from seen where uid = ?", (uid,)).fetchone() is not None

    def mark(self, uid: str, category: str) -> None:
        self.conn.execute("insert or replace into seen values (?, ?)", (uid, category))
        self.conn.commit()


@dataclass
class TriageResult:
    mail: Mail
    triage: Triage


class EmailTriageAgent:
    def __init__(
        self, llm: BaseChatModel, mailbox: Mailbox, store: SeenStore | None = None, max_body_chars: int = 3000
    ):
        self.llm = llm
        self.mailbox = mailbox
        self.store = store or SeenStore()
        self.max_body_chars = max_body_chars

    def classify(self, mail: Mail) -> Triage:
        # strip personal data before it goes to a hosted model
        body, _ = redact_pii(mail.body[: self.max_body_chars])
        prompt = TRIAGE.format(sender=mail.sender, subject=mail.subject, body=body)
        for _ in range(2):
            raw = str(self.llm.invoke(prompt).content)
            try:
                return Triage.model_validate(extract_json(raw))
            except ValueError:
                continue
        # when the model cannot be parsed, surface it to a human instead of dropping it
        return Triage(category="action", summary="could not classify automatically, please read this one")

    def process(self, limit: int = 20) -> list[TriageResult]:
        results = []
        for mail in self.mailbox.fetch_unseen(limit):
            if self.store.seen(mail.uid):
                continue
            triage = self.classify(mail)
            self.store.mark(mail.uid, triage.category)
            results.append(TriageResult(mail, triage))
        order = {"urgent": 0, "action": 1, "fyi": 2, "newsletter": 3, "spam": 4}
        return sorted(results, key=lambda r: order[r.triage.category])

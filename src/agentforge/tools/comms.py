"""Tools that talk to people: email and Zoom meetings. Both are built to be hard to misuse by accident."""

import re
import smtplib
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from email.message import EmailMessage
from typing import Any

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import ToolHttp, get_key, safe

ADDRESS = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")

SmtpFactory = Callable[[], AbstractContextManager[Any]]


def smtp_from_env(env: Mapping[str, str]) -> SmtpFactory:
    host = env.get("SMTP_HOST", "")
    if not host:
        raise ToolExecutionError("missing smtp settings, set SMTP_HOST, SMTP_PORT, SMTP_USER and SMTP_PASSWORD")
    port = int(env.get("SMTP_PORT", "465"))

    def factory() -> AbstractContextManager[Any]:
        class Session:
            def __enter__(self) -> smtplib.SMTP_SSL:
                self.conn = smtplib.SMTP_SSL(host, port, timeout=15)
                self.conn.login(env.get("SMTP_USER", ""), env.get("SMTP_PASSWORD", ""))
                return self.conn

            def __exit__(self, *exc: object) -> None:
                self.conn.quit()

        return Session()

    return factory


def _allowed(address: str, allowed: set[str]) -> bool:
    address = address.lower()
    domain = address.split("@", 1)[1]
    return address in allowed or domain in allowed or "@" + domain in allowed


def send_email_tool(
    sender: str,
    smtp_factory: SmtpFactory | None = None,
    allowed_recipients: set[str] | None = None,
    dry_run: bool = True,
    env: Mapping[str, str] | None = None,
) -> BaseTool:
    """dry_run is on by default, the tool only says what it would send.
    To really send, turn it off and list the addresses or domains it may write to."""
    allow = {a.lower() for a in (allowed_recipients or set())}

    @tool
    @safe
    def send_email(to: str, subject: str, body: str) -> str:
        """Send a plain text email to one recipient."""
        if not ADDRESS.match(to) or any(c in (to + subject) for c in "\r\n"):
            raise ToolExecutionError("invalid recipient or subject")
        if len(body) > 20_000 or len(subject) > 200:
            raise ToolExecutionError("message is too long")
        if allow and not _allowed(to, allow):
            raise ToolExecutionError(f"{to} is not on the allowed recipients list")
        if dry_run:
            return f"dry run, nothing sent. would email {to} with subject '{subject}' ({len(body)} characters)"
        if not allow:
            raise ToolExecutionError("real sending needs an allowed recipients list")
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = sender, to, subject
        msg.set_content(body)
        factory = smtp_factory or smtp_from_env(env if env is not None else {})
        try:
            with factory() as smtp:
                smtp.send_message(msg)
        except (smtplib.SMTPException, OSError) as exc:
            raise ToolExecutionError(f"smtp failed: {exc.__class__.__name__}") from exc
        return f"email sent to {to}"

    return send_email


def zoom_access_token(account_id: str, client_id: str, client_secret: str, http: ToolHttp | None = None) -> str:
    """server to server oauth, the token lasts about an hour"""
    data = (http or ToolHttp()).json(
        "POST",
        "https://zoom.us/oauth/token",
        params={"grant_type": "account_credentials", "account_id": account_id},
        auth=(client_id, client_secret),
    )
    token = data.get("access_token")
    if not token:
        raise ToolExecutionError("zoom did not return a token")
    return str(token)


def zoom_meeting_tool(access_token: str | None = None, http: ToolHttp | None = None, user_id: str = "me") -> BaseTool:
    client = http or ToolHttp()

    @tool
    @safe
    def create_zoom_meeting(topic: str, start_time: str, duration_minutes: int = 30, timezone: str = "UTC") -> str:
        """Schedule a Zoom meeting. start_time is ISO format, YYYY-MM-DDTHH:MM:SS, in the given timezone."""
        token = get_key("ZOOM_ACCESS_TOKEN", access_token)
        if not 5 <= duration_minutes <= 480:
            raise ToolExecutionError("duration must be between 5 and 480 minutes")
        data = client.json(
            "POST",
            f"https://api.zoom.us/v2/users/{user_id}/meetings",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "topic": topic[:200],
                "type": 2,
                "start_time": start_time,
                "duration": duration_minutes,
                "timezone": timezone,
            },
        )
        return (
            f"meeting {data.get('id')} created\njoin: {data.get('join_url')}\npasscode: {data.get('password', 'none')}"
        )

    return create_zoom_meeting

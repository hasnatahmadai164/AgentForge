import re
import secrets
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from agentforge.config import Settings, get_settings

DEFAULT_HOSTS = ["localhost:*", "127.0.0.1:*"]


def build_server(allowed_hosts: list[str] | None = None) -> FastMCP:
    # host checking blocks dns rebinding, list your public hostname here when you deploy
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts or DEFAULT_HOSTS,
        allowed_origins=[],
    )
    # stateless_http means any replica can answer any request, which is what you want behind a load balancer
    mcp = FastMCP("text-tools", stateless_http=True, json_response=True, transport_security=security)

    @mcp.tool()
    def text_stats(text: str) -> dict[str, int]:
        """Count characters, words and lines in a piece of text."""
        return {"characters": len(text), "words": len(text.split()), "lines": len(text.splitlines()) or 1}

    @mcp.tool()
    def slugify(text: str, max_length: int = 60) -> str:
        """Turn a title into a url friendly slug."""
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
        return slug[:max_length].rstrip("-")

    return mcp


class ApiKeyMiddleware:
    """plain asgi middleware so it also guards the streaming mcp endpoint without buffering it"""

    def __init__(self, app: ASGIApp, keys: Iterable[str]):
        self.app = app
        self.keys = [k for k in keys if k]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.keys:
            await self.app(scope, receive, send)
            return
        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        supplied = headers.get("x-api-key", "")
        if any(secrets.compare_digest(supplied, k) for k in self.keys):
            await self.app(scope, receive, send)
            return
        response = JSONResponse(
            {"error": "missing or invalid api key"}, status_code=401, headers={"WWW-Authenticate": "ApiKey"}
        )
        await response(scope, receive, send)


def create_asgi_app(settings: Settings | None = None, allowed_hosts: list[str] | None = None) -> FastAPI:
    s = settings or get_settings()
    mcp = build_server(allowed_hosts)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # the mounted mcp app does not get its own lifespan, so run the session manager here
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="Secure MCP Server", lifespan=lifespan)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app.mount("/", ApiKeyMiddleware(mcp.streamable_http_app(), s.api_key_list))
    return app


app = create_asgi_app()

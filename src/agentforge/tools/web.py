from urllib.parse import urlparse

import httpx
from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError


def fetch_text(
    url: str,
    allowed_domains: set[str],
    client: httpx.Client | None = None,
    max_bytes: int = 100_000,
) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ToolExecutionError("only http and https urls are allowed")
    host = (parsed.hostname or "").lower()
    if not any(host == d or host.endswith("." + d) for d in allowed_domains):
        raise ToolExecutionError(f"domain not allowed: {host}")
    own_client = client is None
    client = client or httpx.Client(timeout=10, follow_redirects=False)
    try:
        resp = client.get(url)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise ToolExecutionError(f"request failed: {exc}") from exc
    finally:
        if own_client:
            client.close()
    return resp.text[:max_bytes]


def make_fetch_tool(allowed_domains: set[str], client: httpx.Client | None = None) -> BaseTool:
    @tool
    def fetch_url(url: str) -> str:
        """Download a web page from an approved domain and return its text."""
        try:
            return fetch_text(url, allowed_domains, client)
        except ToolExecutionError as exc:
            return f"error: {exc}"

    return fetch_url

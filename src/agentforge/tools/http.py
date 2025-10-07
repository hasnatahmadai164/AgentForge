"""Small shared pieces for tools that call web apis: keys, requests, result formatting."""

import functools
import ipaddress
import os
import socket
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from urllib.parse import urlparse

import httpx

from agentforge.errors import ToolExecutionError

Resolver = Callable[..., Any]


def get_key(env_var: str, explicit: str | None = None, env: Mapping[str, str] | None = None) -> str:
    key = explicit or (env if env is not None else os.environ).get(env_var, "")
    if not key:
        raise ToolExecutionError(f"missing api key, set {env_var}")
    return key


class ToolHttp:
    """thin wrapper so every tool fails the same way and tests can inject a mock transport"""

    def __init__(self, client: httpx.Client | None = None, timeout: float = 15.0, max_bytes: int = 500_000):
        self._client = client
        self.timeout = timeout
        self.max_bytes = max_bytes

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        client = self._client or httpx.Client(timeout=self.timeout, follow_redirects=False)
        try:
            resp = client.request(method, url, **kwargs)
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            # keep the body out of the message, some apis echo the key back
            raise ToolExecutionError(f"{urlparse(url).hostname} answered {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise ToolExecutionError(f"request to {urlparse(url).hostname} failed: {exc.__class__.__name__}") from exc
        finally:
            if self._client is None:
                client.close()
        if len(resp.content) > self.max_bytes:
            raise ToolExecutionError("response is too large")
        return resp

    def json(self, method: str, url: str, **kwargs: Any) -> Any:
        try:
            return self.request(method, url, **kwargs).json()
        except ValueError as exc:
            raise ToolExecutionError("the service did not return json") from exc


def format_results(items: Sequence[Mapping[str, Any]], empty: str = "no results") -> str:
    """numbered list the model can cite, each item is title, url and a short snippet"""
    if not items:
        return empty
    lines = []
    for i, it in enumerate(items, start=1):
        snippet = " ".join((it.get("snippet") or "").split())[:300]
        lines.append(f"[{i}] {it.get('title') or 'untitled'}\n{it.get('url', '')}\n{snippet}".rstrip())
    return "\n\n".join(lines)


def assert_public_url(url: str, resolver: Resolver = socket.getaddrinfo) -> str:
    """refuses non http urls and anything that points at a private or local address.
    DNS can still change between this check and the request, so treat it as one layer, not the only one."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ToolExecutionError("only http and https urls are allowed")
    host = parsed.hostname
    if not host:
        raise ToolExecutionError("url has no host")
    try:
        infos = resolver(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except OSError as exc:
        raise ToolExecutionError(f"could not resolve {host}") from exc
    for info in infos:
        addr = ipaddress.ip_address(info[4][0])
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved or addr.is_multicast:
            raise ToolExecutionError("urls that point at private or local addresses are blocked")
    return url


def safe(fn: Callable[..., str]) -> Callable[..., str]:
    """tools return their error as text, so the model can read it and try something else"""

    # wraps keeps the signature visible, langchain builds the tool schema from it
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        try:
            return fn(*args, **kwargs)
        except ToolExecutionError as exc:
            return f"error: {exc}"

    return wrapper

"""Ready made connection settings for popular MCP servers, in the format that langchain-mcp-adapters expects.

    from langchain_mcp_adapters.client import MultiServerMCPClient
    client = MultiServerMCPClient({name: mcp_connection(name) for name in ["firecrawl", "airbnb"]})

These are community packages started with npx, so node must be installed. Check each package's own
docs before trusting it with an account, especially the Gmail and Calendar ones."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from agentforge.errors import ToolExecutionError


@dataclass(frozen=True)
class McpPreset:
    package: str
    description: str
    needs_env: tuple[str, ...] = ()
    extra_args: tuple[str, ...] = ()
    notes: str = ""


MCP_PRESETS: dict[str, McpPreset] = {
    "firecrawl": McpPreset("firecrawl-mcp", "scrape, crawl and search the web", ("FIRECRAWL_API_KEY",)),
    "perplexity": McpPreset("@chatmcp/server-perplexity-ask", "ask Perplexity for sourced answers", ("PERPLEXITY_API_KEY",)),
    "github": McpPreset(
        "@modelcontextprotocol/server-github", "repositories, issues and pull requests", ("GITHUB_PERSONAL_ACCESS_TOKEN",)
    ),
    "airbnb": McpPreset(
        "@openbnb/mcp-server-airbnb", "search Airbnb listings", extra_args=("--ignore-robots-txt",),
        notes="the flag ignores the site's robots.txt, only use it where that is allowed",
    ),  # fmt: skip
    "travel_planner": McpPreset(
        "@gongrzhe/server-travelplanner-mcp", "places, directions and travel planning with Google Maps", ("GOOGLE_MAPS_API_KEY",)
    ),
    "gmail": McpPreset(
        "@gongrzhe/server-gmail-autoauth-mcp", "read and send Gmail", notes="runs a one time browser login, scope it to a test account first"
    ),
    "google_calendar": McpPreset(
        "@gongrzhe/server-calendar-autoauth-mcp", "read and create Google Calendar events", notes="runs a one time browser login"
    ),
}  # fmt: skip


def missing_env(name: str, env: Mapping[str, str] | None = None) -> list[str]:
    source = env if env is not None else os.environ
    return [v for v in MCP_PRESETS[name].needs_env if not source.get(v)]


def mcp_connection(name: str, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    if name not in MCP_PRESETS:
        raise ToolExecutionError(f"unknown mcp preset {name}, choose from: {', '.join(sorted(MCP_PRESETS))}")
    source = env if env is not None else os.environ
    missing = missing_env(name, source)
    if missing:
        raise ToolExecutionError(f"{name} needs {', '.join(missing)} in the environment")
    preset = MCP_PRESETS[name]
    return {
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", preset.package, *preset.extra_args],
        "env": {
            "PATH": source.get("PATH", ""),
            "HOME": source.get("HOME", ""),
            **{v: source[v] for v in preset.needs_env},
        },
    }

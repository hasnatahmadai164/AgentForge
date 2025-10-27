"""One place that lists every ready made tool, what it needs, and how to build it.

tools = build_tools(["web_search", "wikipedia", "python"])
agentforge tools          # shows which ones work with your current keys"""

import importlib.util
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from langchain_core.tools import BaseTool

from agentforge.errors import ToolExecutionError
from agentforge.tools import (
    browser,
    code_sandbox,
    comms,
    data,
    finance,
    knowledge,
    media,
    reasoning,
    scrape,
    search,
    utility,
)
from agentforge.tools.math_tools import calculator, current_time

Context = Mapping[str, Any]
Factory = Callable[[Mapping[str, str], Context], list[BaseTool]]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    group: str
    description: str
    build: Factory
    needs_env: tuple[str, ...] = ()
    needs_package: str | None = None  # import name
    install_hint: str = ""
    needs_context: str | None = None  # an object the caller must hand in, such as a dataframe
    any_env: tuple[str, ...] = ()  # ready when at least one of these is set


def _flag(env: Mapping[str, str], name: str) -> bool:
    return env.get(name, "").lower() in {"1", "true", "yes"}


def _email(env: Mapping[str, str], ctx: Context) -> list[BaseTool]:
    allowed = {a.strip() for a in env.get("EMAIL_ALLOWED", "").split(",") if a.strip()}
    send = _flag(env, "EMAIL_SEND")
    return [
        comms.send_email_tool(
            env.get("EMAIL_FROM", "agent@localhost"), allowed_recipients=allowed, dry_run=not send, env=env
        )
    ]


def _browser(env: Mapping[str, str], ctx: Context) -> list[BaseTool]:
    domains = {d.strip() for d in env.get("BROWSER_ALLOWED_DOMAINS", "").split(",") if d.strip()}
    return browser.browser_tools(browser.BrowserSession(allowed_domains=domains or None))


def _key(env: Mapping[str, str], name: str) -> str | None:
    return env.get(name) or None


CATALOG: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in [
        ToolSpec("web_search", "search", "best available web search for the keys you have, free DuckDuckGo otherwise",
                 lambda e, c: [search.default_search_tool(e)], needs_package=None),
        ToolSpec("duckduckgo", "search", "DuckDuckGo search, no key", lambda e, c: [search.duckduckgo_search_tool()],
                 needs_package="ddgs", install_hint="pip install 'agentforge[search]'"),
        ToolSpec("tavily", "search", "Tavily web search", lambda e, c: [search.tavily_search_tool(_key(e, "TAVILY_API_KEY"))],
                 needs_env=("TAVILY_API_KEY",)),
        ToolSpec("exa", "search", "Exa semantic search", lambda e, c: [search.exa_search_tool(_key(e, "EXA_API_KEY"))],
                 needs_env=("EXA_API_KEY",)),
        ToolSpec("google_search", "search", "Google results through SerpApi", lambda e, c: [search.serpapi_search_tool(_key(e, "SERPAPI_API_KEY"))],
                 needs_env=("SERPAPI_API_KEY",)),
        ToolSpec("flights", "search", "one way flight search through SerpApi", lambda e, c: [search.serpapi_flights_tool(_key(e, "SERPAPI_API_KEY"))],
                 needs_env=("SERPAPI_API_KEY",)),
        ToolSpec("hackernews", "search", "top and searchable Hacker News stories, no key", lambda e, c: search.hackernews_tools()),
        ToolSpec("firecrawl", "reading", "scrape and search with Firecrawl", lambda e, c: scrape.firecrawl_tools(_key(e, "FIRECRAWL_API_KEY")),
                 needs_env=("FIRECRAWL_API_KEY",)),
        ToolSpec("read_article", "reading", "download and clean an article, no key", lambda e, c: [scrape.read_article_tool()]),
        ToolSpec("wikipedia", "knowledge", "Wikipedia summaries, no key", lambda e, c: [knowledge.wikipedia_tool()]),
        ToolSpec("arxiv", "knowledge", "search arXiv papers, no key", lambda e, c: [knowledge.arxiv_tool()]),
        ToolSpec("stocks", "finance", "stock quotes and price history", lambda e, c: finance.finance_tools(),
                 needs_package="yfinance", install_hint="pip install 'agentforge[finance]'"),
        ToolSpec("python", "code", "run short python programs in a restricted subprocess", lambda e, c: [code_sandbox.make_python_tool()]),
        ToolSpec("image", "media", "generate images with the OpenAI images api", lambda e, c: [media.dalle_image_tool(_key(e, "OPENAI_API_KEY"))],
                 needs_env=("OPENAI_API_KEY",)),
        ToolSpec("reasoning", "reasoning", "think and analyze scratchpad", lambda e, c: reasoning.reasoning_tools()),
        ToolSpec("email", "comms", "send email, dry run unless EMAIL_SEND=1 and EMAIL_ALLOWED is set", _email),
        ToolSpec("zoom", "comms", "schedule Zoom meetings", lambda e, c: [comms.zoom_meeting_tool(_key(e, "ZOOM_ACCESS_TOKEN"))],
                 needs_env=("ZOOM_ACCESS_TOKEN",)),
        ToolSpec("browser", "browser", "headless browser: open, read, click and type", _browser,
                 needs_package="playwright", install_hint="pip install 'agentforge[browser]' && playwright install chromium"),
        ToolSpec("dataframe", "data", "questions about a pandas table", lambda e, c: data.dataframe_tools(c["dataframe"]),
                 needs_package="pandas", install_hint="pip install 'agentforge[data]'", needs_context="dataframe"),
        ToolSpec("duckdb", "data", "read only sql over csv files and dataframes", lambda e, c: data.duckdb_tools(data.DuckDbQuery(c["tables"])),
                 needs_package="duckdb", install_hint="pip install 'agentforge[data]'", needs_context="tables"),
        ToolSpec("weather", "everyday", "current weather, no key", lambda e, c: [utility.weather_tool()]),
        ToolSpec("time_zone", "everyday", "local time in any time zone", lambda e, c: [utility.time_in_zone]),
        ToolSpec("units", "everyday", "unit conversion, tips, interest and areas",
                 lambda e, c: [utility.unit_convert, utility.calculate_tip, utility.compound_interest, utility.shape_area]),
        ToolSpec("recipes", "everyday", "recipe search, no key", lambda e, c: [utility.recipe_search_tool()]),
        ToolSpec("todos", "everyday", "in memory todo list", lambda e, c: utility.TodoList().tools()),
        ToolSpec("reminders", "everyday", "in memory reminders", lambda e, c: utility.Reminders().tools()),
        ToolSpec("calculator", "everyday", "safe arithmetic and the current time", lambda e, c: [calculator, current_time]),
    ]
}  # fmt: skip


def status(spec: ToolSpec, env: Mapping[str, str] | None = None, context: Context | None = None) -> str:
    """ready, or the first thing that is missing"""
    source = env if env is not None else os.environ
    for var in spec.needs_env:
        if not source.get(var):
            return f"needs {var}"
    if spec.needs_package and importlib.util.find_spec(spec.needs_package) is None:
        return f"needs package: {spec.install_hint or spec.needs_package}"
    if spec.needs_context and spec.needs_context not in (context or {}):
        return f"needs {spec.needs_context} passed in code"
    return "ready"


def build_tools(
    names: list[str], env: Mapping[str, str] | None = None, context: Context | None = None
) -> list[BaseTool]:
    source = env if env is not None else os.environ
    ctx = context or {}
    tools: list[BaseTool] = []
    seen: set[str] = set()
    for name in names:
        spec = CATALOG.get(name)
        if spec is None:
            raise ToolExecutionError(f"unknown tool {name}, run 'agentforge tools' to see the list")
        state = status(spec, source, ctx)
        if state != "ready":
            raise ToolExecutionError(f"{name} is not ready: {state}")
        for t in spec.build(source, ctx):
            if t.name not in seen:
                seen.add(t.name)
                tools.append(t)
    return tools


def describe(env: Mapping[str, str] | None = None) -> list[dict[str, str]]:
    return [
        {"name": s.name, "group": s.group, "description": s.description, "status": status(s, env)}
        for s in CATALOG.values()
    ]

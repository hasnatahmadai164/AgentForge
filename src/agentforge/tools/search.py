"""Web search tools. Each factory returns a LangChain tool, so you can hand it straight to an agent."""

from collections.abc import Callable, Mapping
from typing import Any

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import ToolHttp, format_results, get_key, safe

MAX_RESULTS = 10


def _limit(n: int) -> int:
    return max(1, min(int(n), MAX_RESULTS))


def tavily_search_tool(api_key: str | None = None, http: ToolHttp | None = None) -> BaseTool:
    client = http or ToolHttp()

    @tool
    @safe
    def tavily_search(query: str, max_results: int = 5) -> str:
        """Search the web with Tavily. Good for current events and general questions."""
        key = get_key("TAVILY_API_KEY", api_key)
        data = client.json(
            "POST",
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": query, "max_results": _limit(max_results)},
        )
        return format_results(
            [
                {"title": r.get("title"), "url": r.get("url"), "snippet": r.get("content")}
                for r in data.get("results", [])
            ]
        )

    return tavily_search


def exa_search_tool(api_key: str | None = None, http: ToolHttp | None = None) -> BaseTool:
    client = http or ToolHttp()

    @tool
    @safe
    def exa_search(query: str, max_results: int = 5) -> str:
        """Search the web with Exa, which finds pages by meaning. Good for research and finding similar content."""
        key = get_key("EXA_API_KEY", api_key)
        data = client.json(
            "POST",
            "https://api.exa.ai/search",
            headers={"x-api-key": key},
            json={"query": query, "numResults": _limit(max_results), "contents": {"text": {"maxCharacters": 600}}},
        )
        return format_results(
            [{"title": r.get("title"), "url": r.get("url"), "snippet": r.get("text")} for r in data.get("results", [])]
        )

    return exa_search


def serpapi_search_tool(api_key: str | None = None, http: ToolHttp | None = None) -> BaseTool:
    client = http or ToolHttp()

    @tool
    @safe
    def google_search(query: str, max_results: int = 5) -> str:
        """Search Google through SerpApi and return the top organic results."""
        key = get_key("SERPAPI_API_KEY", api_key)
        data = client.json(
            "GET",
            "https://serpapi.com/search.json",
            params={"engine": "google", "q": query, "api_key": key, "num": _limit(max_results)},
        )
        rows = data.get("organic_results", [])[: _limit(max_results)]
        return format_results(
            [{"title": r.get("title"), "url": r.get("link"), "snippet": r.get("snippet")} for r in rows]
        )

    return google_search


def serpapi_flights_tool(api_key: str | None = None, http: ToolHttp | None = None) -> BaseTool:
    client = http or ToolHttp()

    @tool
    @safe
    def search_flights(origin: str, destination: str, date: str) -> str:
        """Find one way flights. Use 3 letter airport codes like JFK and the date as YYYY-MM-DD."""
        key = get_key("SERPAPI_API_KEY", api_key)
        data = client.json(
            "GET",
            "https://serpapi.com/search.json",
            params={
                "engine": "google_flights",
                "departure_id": origin.upper(),
                "arrival_id": destination.upper(),
                "outbound_date": date,
                "type": 2,
                "currency": "USD",
                "api_key": key,
            },
        )
        options = (data.get("best_flights") or []) + (data.get("other_flights") or [])
        if not options:
            return "no flights found"
        lines = []
        for opt in options[:5]:
            legs = opt.get("flights", [])
            route = " then ".join(
                f"{leg.get('airline', '?')} {leg.get('flight_number', '')} "
                f"{leg.get('departure_airport', {}).get('id', '?')} to {leg.get('arrival_airport', {}).get('id', '?')}"
                for leg in legs
            )
            lines.append(f"{route}, {opt.get('total_duration', '?')} min, price {opt.get('price', '?')}")
        return "\n".join(lines)

    return search_flights


def duckduckgo_search_tool(search_fn: Callable[[str, int], list[Mapping[str, Any]]] | None = None) -> BaseTool:
    """needs no key. pass search_fn in tests, otherwise the ddgs package does the work"""

    def default_search(query: str, n: int) -> list[Mapping[str, Any]]:
        try:
            from ddgs import DDGS
        except ImportError as exc:
            raise ToolExecutionError("install ddgs: pip install 'agentforge[search]'") from exc
        try:
            return list(DDGS().text(query, max_results=n))
        except Exception as exc:  # the package raises its own exception types
            raise ToolExecutionError(f"duckduckgo search failed: {exc.__class__.__name__}") from exc

    run = search_fn or default_search

    @tool
    @safe
    def duckduckgo_search(query: str, max_results: int = 5) -> str:
        """Search the web with DuckDuckGo. Needs no api key."""
        rows = run(query, _limit(max_results))
        return format_results([{"title": r.get("title"), "url": r.get("href"), "snippet": r.get("body")} for r in rows])

    return duckduckgo_search


def hackernews_tools(http: ToolHttp | None = None) -> list[BaseTool]:
    client = http or ToolHttp()

    @tool
    @safe
    def hackernews_top(limit: int = 5) -> str:
        """List the current top stories on Hacker News."""
        ids = client.json("GET", "https://hacker-news.firebaseio.com/v0/topstories.json")[: _limit(limit)]
        items = []
        for story_id in ids:
            item = client.json("GET", f"https://hacker-news.firebaseio.com/v0/item/{int(story_id)}.json") or {}
            items.append(
                {
                    "title": item.get("title"),
                    "url": item.get("url") or f"https://news.ycombinator.com/item?id={story_id}",
                    "snippet": f"{item.get('score', 0)} points by {item.get('by', '?')}",
                }
            )
        return format_results(items)

    @tool
    @safe
    def hackernews_search(query: str, limit: int = 5) -> str:
        """Search Hacker News stories."""
        data = client.json(
            "GET",
            "https://hn.algolia.com/api/v1/search",
            params={"query": query, "tags": "story", "hitsPerPage": _limit(limit)},
        )
        return format_results(
            [
                {
                    "title": h.get("title"),
                    "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                    "snippet": f"{h.get('points', 0)} points by {h.get('author', '?')}",
                }
                for h in data.get("hits", [])
            ]
        )

    return [hackernews_top, hackernews_search]


def default_search_tool(env: Mapping[str, str], http: ToolHttp | None = None) -> BaseTool:
    """pick the best provider that has a key, and fall back to duckduckgo which needs none"""
    if env.get("TAVILY_API_KEY"):
        return tavily_search_tool(env["TAVILY_API_KEY"], http)
    if env.get("EXA_API_KEY"):
        return exa_search_tool(env["EXA_API_KEY"], http)
    if env.get("SERPAPI_API_KEY"):
        return serpapi_search_tool(env["SERPAPI_API_KEY"], http)
    return duckduckgo_search_tool()

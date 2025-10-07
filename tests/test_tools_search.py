import json

import httpx

from agentforge.tools.http import ToolHttp
from agentforge.tools.search import (
    default_search_tool,
    duckduckgo_search_tool,
    exa_search_tool,
    hackernews_tools,
    serpapi_flights_tool,
    serpapi_search_tool,
    tavily_search_tool,
)


def http_with(handler):
    calls = []

    def wrapped(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    return ToolHttp(httpx.Client(transport=httpx.MockTransport(wrapped))), calls


def test_tavily_sends_key_and_formats_results():
    http, calls = http_with(
        lambda r: httpx.Response(
            200, json={"results": [{"title": "Page", "url": "https://a.test", "content": "hello  world"}]}
        )
    )
    out = tavily_search_tool("k1", http).invoke({"query": "x", "max_results": 3})
    assert "[1] Page" in out and "https://a.test" in out and "hello world" in out
    assert calls[0].headers["authorization"] == "Bearer k1"
    assert json.loads(calls[0].content) == {"query": "x", "max_results": 3}


def test_result_count_is_capped():
    http, calls = http_with(lambda r: httpx.Response(200, json={"results": []}))
    tavily_search_tool("k", http).invoke({"query": "x", "max_results": 500})
    assert json.loads(calls[0].content)["max_results"] == 10


def test_missing_key_comes_back_as_text(monkeypatch):
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    out = exa_search_tool(http=http_with(lambda r: httpx.Response(200, json={}))[0]).invoke({"query": "x"})
    assert out == "error: missing api key, set EXA_API_KEY"


def test_exa_request_shape():
    http, calls = http_with(
        lambda r: httpx.Response(200, json={"results": [{"title": "T", "url": "https://e.test", "text": "body"}]})
    )
    out = exa_search_tool("ek", http).invoke({"query": "similar things"})
    body = json.loads(calls[0].content)
    assert calls[0].headers["x-api-key"] == "ek" and body["query"] == "similar things" and "contents" in body
    assert "body" in out


def test_serpapi_search_and_flights():
    def handler(request):
        if request.url.params["engine"] == "google":
            return httpx.Response(
                200, json={"organic_results": [{"title": "A", "link": "https://g.test", "snippet": "s"}]}
            )
        return httpx.Response(
            200,
            json={
                "best_flights": [
                    {
                        "flights": [
                            {
                                "airline": "Air",
                                "flight_number": "AB 1",
                                "departure_airport": {"id": "JFK"},
                                "arrival_airport": {"id": "LAX"},
                            }
                        ],
                        "total_duration": 360,
                        "price": 250,
                    }
                ]
            },
        )

    http, calls = http_with(handler)
    assert "https://g.test" in serpapi_search_tool("sk", http).invoke({"query": "q"})
    out = serpapi_flights_tool("sk", http).invoke({"origin": "jfk", "destination": "lax", "date": "travel-date"})
    assert "JFK to LAX" in out and "price 250" in out
    assert calls[1].url.params["departure_id"] == "JFK"


def test_http_errors_become_readable_text_without_leaking_the_key():
    http, _ = http_with(lambda r: httpx.Response(401, text="bad key sk-secret"))
    out = tavily_search_tool("sk-secret", http).invoke({"query": "x"})
    assert out == "error: api.tavily.com answered 401" and "secret" not in out


def test_network_failure():
    def boom(request):
        raise httpx.ConnectError("down")

    out = tavily_search_tool("k", ToolHttp(httpx.Client(transport=httpx.MockTransport(boom)))).invoke({"query": "x"})
    assert out.startswith("error: request to api.tavily.com failed")


def test_duckduckgo_uses_injected_search():
    tool = duckduckgo_search_tool(lambda q, n: [{"title": "Duck", "href": "https://d.test", "body": f"{q} {n}"}])
    assert "Duck" in tool.invoke({"query": "ducks", "max_results": 2}) and "ducks 2" in tool.invoke(
        {"query": "ducks", "max_results": 2}
    )


def test_hackernews():
    def handler(request):
        url = str(request.url)
        if url.endswith("topstories.json"):
            return httpx.Response(200, json=[1, 2, 3])
        if "item/" in url:
            return httpx.Response(200, json={"title": "Story", "score": 10, "by": "pg"})
        return httpx.Response(200, json={"hits": [{"title": "Found", "points": 5, "author": "x", "objectID": "9"}]})

    top, search = hackernews_tools(http_with(handler)[0])
    out = top.invoke({"limit": 2})
    assert out.count("Story") == 2 and "news.ycombinator.com/item?id=1" in out
    assert "item?id=9" in search.invoke({"query": "rust"})


def test_default_search_prefers_keyed_providers():
    assert default_search_tool({"TAVILY_API_KEY": "t"}).name == "tavily_search"
    assert default_search_tool({"EXA_API_KEY": "e"}).name == "exa_search"
    assert default_search_tool({"SERPAPI_API_KEY": "s"}).name == "google_search"
    assert default_search_tool({}).name == "duckduckgo_search"

import pytest

from agentforge.errors import ToolExecutionError
from agentforge.tools.catalog import CATALOG, build_tools, describe, status

ALL_KEYS = {
    "TAVILY_API_KEY": "t",
    "EXA_API_KEY": "e",
    "SERPAPI_API_KEY": "s",
    "FIRECRAWL_API_KEY": "f",
    "OPENAI_API_KEY": "o",
    "ZOOM_ACCESS_TOKEN": "z",
}


def test_catalog_has_the_groups_we_promise():
    groups = {s.group for s in CATALOG.values()}
    assert {
        "search",
        "reading",
        "knowledge",
        "finance",
        "code",
        "media",
        "reasoning",
        "comms",
        "browser",
        "data",
        "everyday",
    } <= groups
    assert len(CATALOG) >= 25


def test_status_reports_the_first_missing_thing():
    assert status(CATALOG["tavily"], {}) == "needs TAVILY_API_KEY"
    assert status(CATALOG["tavily"], {"TAVILY_API_KEY": "x"}) == "ready"
    assert status(CATALOG["dataframe"], {}, {}).startswith("needs dataframe")
    assert status(CATALOG["wikipedia"], {}) == "ready"


def test_build_refuses_tools_that_are_not_ready():
    with pytest.raises(ToolExecutionError, match="needs EXA_API_KEY"):
        build_tools(["exa"], {})
    with pytest.raises(ToolExecutionError, match="unknown tool"):
        build_tools(["teleport"], {})


def test_every_ready_tool_builds_and_names_do_not_collide():
    pd = pytest.importorskip("pandas")
    pytest.importorskip("duckdb")
    ctx = {"dataframe": pd.DataFrame({"a": [1]}), "tables": {"t": pd.DataFrame({"a": [1]})}}
    # browser, stocks and duckduckgo need optional packages, so only build what is ready here
    ready = [n for n, s in CATALOG.items() if status(s, ALL_KEYS, ctx) == "ready" and n != "browser"]
    assert len(ready) >= 22
    tools = build_tools(ready, ALL_KEYS, ctx)
    names = [t.name for t in tools]
    assert len(names) == len(set(names))
    assert all(t.description for t in tools)


def test_keyless_default_uses_duckduckgo_and_keyed_default_uses_the_key():
    assert build_tools(["web_search"], {"TAVILY_API_KEY": "x"})[0].name == "tavily_search"
    assert build_tools(["web_search"], {})[0].name == "duckduckgo_search"


def test_email_tool_is_dry_run_unless_switched_on():
    tool = build_tools(["email"], {})[0]
    assert tool.invoke({"to": "a@b.test", "subject": "s", "body": "b"}).startswith("dry run")


def test_describe_lists_everything_with_a_status():
    rows = describe({})
    assert len(rows) == len(CATALOG) and all(r["status"] for r in rows)

import sqlite3
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sql_server import build_server, seed_demo_db

SERVER = Path(__file__).resolve().parents[1] / "sql_server.py"


def test_seed_is_idempotent(tmp_path):
    db = seed_demo_db(tmp_path / "d.db")
    seed_demo_db(db)
    count = sqlite3.connect(db).execute("select count(*) from customers").fetchone()[0]
    assert count == 4


async def test_tools_and_resource_registered(tmp_path):
    mcp = build_server(seed_demo_db(tmp_path / "d.db"))
    assert {t.name for t in await mcp.list_tools()} == {"get_schema", "run_select"}
    assert [str(r.uri) for r in await mcp.list_resources()] == ["schema://main"]


async def test_select_works_and_limit_is_capped(tmp_path):
    mcp = build_server(seed_demo_db(tmp_path / "d.db"), max_rows=2)
    _, structured = await mcp.call_tool("run_select", {"sql": "select name from customers order by id", "limit": 50})
    lines = structured["result"].splitlines()
    assert lines[0] == "name" and len(lines) == 3  # header plus two rows


@pytest.mark.parametrize(
    "sql", ["drop table customers", "delete from orders", "select 1; select 2", "pragma table_info(orders)"]
)
async def test_writes_and_odd_statements_are_refused(tmp_path, sql):
    mcp = build_server(seed_demo_db(tmp_path / "d.db"))
    with pytest.raises(Exception):
        await mcp.call_tool("run_select", {"sql": sql})


async def test_over_stdio_error_is_flagged(tmp_path):
    db = seed_demo_db(tmp_path / "d.db")
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env={"SQL_DB": str(db)})
    async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
        await session.initialize()
        bad = await session.call_tool("run_select", {"sql": "drop table orders"})
        assert bad.isError
        ok = await session.call_tool("run_select", {"sql": "select count(*) as n from orders"})
        assert not ok.isError and "6" in ok.content[0].text

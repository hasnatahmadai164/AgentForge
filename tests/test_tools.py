import sqlite3

import httpx
import pytest

from agentforge.errors import ToolExecutionError
from agentforge.tools.files import Sandbox, make_file_tools
from agentforge.tools.math_tools import calculator, safe_eval
from agentforge.tools.registry import ToolRegistry
from agentforge.tools.sql import make_sql_tools, run_query, validate_readonly
from agentforge.tools.web import fetch_text


def test_safe_eval_basic():
    assert safe_eval("(12 + 8) * 3 / 4") == 15
    assert safe_eval("-2 ** 2") == -4


@pytest.mark.parametrize("expr", ["__import__('os')", "2 ** 1000", "1/0", "abs(3)", "x + 1"])
def test_safe_eval_rejects_bad_input(expr):
    with pytest.raises(ToolExecutionError):
        safe_eval(expr)


def test_calculator_tool_formats():
    assert calculator.invoke({"expression": "10 / 4"}) == "2.5"
    assert calculator.invoke({"expression": "6 * 7"}) == "42"
    assert calculator.invoke({"expression": "1 / 0"}).startswith("error")


def test_sandbox_blocks_escape(tmp_path):
    box = Sandbox(tmp_path)
    box.write("notes/a.txt", "hello")
    assert box.read("notes/a.txt") == "hello"
    with pytest.raises(ToolExecutionError):
        box.read("../secret.txt")
    with pytest.raises(ToolExecutionError):
        box.write("/etc/passwd", "x")


def test_file_tools_readonly_by_default(tmp_path):
    box = Sandbox(tmp_path)
    assert {t.name for t in make_file_tools(box)} == {"list_files", "read_file"}
    assert "write_file" in {t.name for t in make_file_tools(box, writable=True)}


def _db(tmp_path):
    path = tmp_path / "t.db"
    conn = sqlite3.connect(path)
    conn.execute("create table users(id integer primary key, name text)")
    conn.executemany("insert into users(name) values (?)", [("ann",), ("bo",)])
    conn.commit()
    conn.close()
    return path


def test_sql_readonly_validation():
    assert validate_readonly("select 1;") == "select 1"
    for bad in ["drop table x", "select 1; select 2", "delete from users", "select * from a where 1=1 union update b"]:
        with pytest.raises(ToolExecutionError):
            validate_readonly(bad)


def test_sql_runs_and_tools_work(tmp_path):
    db = _db(tmp_path)
    cols, rows = run_query(db, "select name from users order by id")
    assert cols == ["name"] and rows == [("ann",), ("bo",)]
    schema, query = make_sql_tools(db)
    assert "create table users" in schema.invoke({}).lower()
    assert "ann" in query.invoke({"sql": "select * from users"})
    assert query.invoke({"sql": "drop table users"}).startswith("error")


def test_fetch_respects_allowlist():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="page body")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert fetch_text("https://docs.example.com/x", {"example.com"}, client) == "page body"
    with pytest.raises(ToolExecutionError):
        fetch_text("https://evil.com/x", {"example.com"}, client)
    with pytest.raises(ToolExecutionError):
        fetch_text("file:///etc/passwd", {"example.com"}, client)


def test_registry_rejects_duplicates():
    reg = ToolRegistry([calculator])
    assert reg.names() == ["calculator"]
    with pytest.raises(ToolExecutionError):
        reg.register(calculator)
    with pytest.raises(ToolExecutionError):
        reg.get("missing")

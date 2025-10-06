import re
import sqlite3
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError

_forbidden = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex|truncate)\b",
    re.IGNORECASE,
)


def validate_readonly(sql: str) -> str:
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise ToolExecutionError("empty query")
    if ";" in cleaned:
        raise ToolExecutionError("only one statement is allowed")
    if not re.match(r"^(select|with)\b", cleaned, re.IGNORECASE):
        raise ToolExecutionError("only select queries are allowed")
    if _forbidden.search(cleaned):
        raise ToolExecutionError("query contains a forbidden keyword")
    return cleaned


def run_query(db_path: str | Path, sql: str, limit: int = 50) -> tuple[list[str], list[tuple[Any, ...]]]:
    query = validate_readonly(sql)
    # mode=ro means sqlite itself refuses writes even if validation missed something
    uri = f"file:{Path(db_path).resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        cur = conn.execute(query)
        cols = [c[0] for c in cur.description or []]
        rows = cur.fetchmany(limit)
    except sqlite3.Error as exc:
        raise ToolExecutionError(f"sql error: {exc}") from exc
    finally:
        conn.close()
    return cols, rows


def describe_schema(db_path: str | Path) -> str:
    uri = f"file:{Path(db_path).resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute("select name, sql from sqlite_master where type = 'table' order by name").fetchall()
    finally:
        conn.close()
    return "\n\n".join(r[1] for r in rows if r[1])


def format_rows(cols: list[str], rows: list[tuple[Any, ...]]) -> str:
    if not rows:
        return "no rows"
    lines = [" | ".join(cols)]
    lines += [" | ".join(str(v) for v in row) for row in rows]
    return "\n".join(lines)


def make_sql_tools(db_path: str | Path) -> list[BaseTool]:
    @tool
    def get_schema() -> str:
        """Return the CREATE TABLE statements of the database."""
        return describe_schema(db_path)

    @tool
    def query_database(sql: str) -> str:
        """Run a single read only SELECT query and return the rows."""
        try:
            cols, rows = run_query(db_path, sql)
        except ToolExecutionError as exc:
            return f"error: {exc}"
        return format_rows(cols, rows)

    return [get_schema, query_database]

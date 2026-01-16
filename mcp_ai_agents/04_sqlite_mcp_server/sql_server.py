import os
import sqlite3
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from agentforge.errors import ToolExecutionError
from agentforge.tools.sql import describe_schema, format_rows, run_query

SEED = """
create table customers (id integer primary key, name text not null, country text not null);
create table orders (id integer primary key, customer_id integer references customers(id), total real not null, status text not null);
insert into customers(name, country) values ('Ada', 'UK'), ('Linus', 'FI'), ('Grace', 'US'), ('Alan', 'UK');
insert into orders(customer_id, total, status) values
  (1, 120.5, 'paid'), (1, 80.0, 'paid'), (2, 45.25, 'refunded'), (3, 300.0, 'paid'), (4, 19.99, 'pending'), (3, 75.0, 'paid');
"""


def seed_demo_db(path: str | Path) -> Path:
    path = Path(path)
    if path.exists():
        return path
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SEED)
        conn.commit()
    finally:
        conn.close()
    return path


def build_server(db_path: str | Path, max_rows: int = 100) -> FastMCP:
    mcp = FastMCP("sqlite")

    @mcp.resource("schema://main")
    def schema_resource() -> str:
        return describe_schema(db_path)

    @mcp.tool()
    def get_schema() -> str:
        """Return the CREATE TABLE statements for the database."""
        return describe_schema(db_path)

    @mcp.tool()
    def run_select(sql: str, limit: int = 20) -> str:
        """Run one read only SELECT statement and return the rows as text."""
        try:
            cols, rows = run_query(db_path, sql, limit=min(max(limit, 1), max_rows))
        except ToolExecutionError as exc:
            raise ValueError(str(exc)) from exc
        return format_rows(cols, rows)

    @mcp.prompt()
    def analyze_table(table: str) -> str:
        return f"Look at the schema, then run a few SELECT queries to profile the table '{table}': row count, null counts and top values."

    return mcp


def main() -> None:
    db = seed_demo_db(os.environ.get("SQL_DB", "demo.db"))
    build_server(db).run()


if __name__ == "__main__":
    main()

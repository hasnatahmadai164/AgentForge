"""Tools for questions about tables: pandas for small frames, duckdb for sql over csv files."""

from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import safe
from agentforge.tools.sql import format_rows, validate_readonly

OPS = {"==", "!=", ">", ">=", "<", "<=", "contains"}
HOW = {"sum", "mean", "min", "max", "count", "median"}
MAX_ROWS = 50


def _col(df: Any, name: str) -> str:
    if name not in df.columns:
        raise ToolExecutionError(f"no column named {name}. columns are: {', '.join(map(str, df.columns))}")
    return name


def dataframe_tools(df: Any) -> list[BaseTool]:
    """a fixed set of safe operations. the model picks columns and operators, it never writes code"""

    @tool
    @safe
    def describe_data() -> str:
        """Describe the table: its size, column types and basic statistics."""
        types = ", ".join(f"{c} ({t})" for c, t in df.dtypes.astype(str).items())
        stats = df.describe(include="all").round(2).to_string()
        return f"{len(df)} rows, {len(df.columns)} columns\ncolumns: {types}\n\n{stats[:3000]}"

    @tool
    @safe
    def show_rows(count: int = 5) -> str:
        """Show the first rows of the table."""
        return df.head(max(1, min(int(count), MAX_ROWS))).to_string(index=False)

    @tool
    @safe
    def filter_rows(column: str, op: str, value: str, limit: int = 10) -> str:
        """Filter rows where column op value. op is one of ==, !=, >, >=, <, <= or contains."""
        _col(df, column)
        if op not in OPS:
            raise ToolExecutionError(f"op must be one of {', '.join(sorted(OPS))}")
        series = df[column]
        if op == "contains":
            mask = series.astype(str).str.contains(value, case=False, regex=False)
        else:
            from pandas.api.types import is_bool_dtype, is_numeric_dtype

            try:
                target: Any = float(value) if is_numeric_dtype(series) and not is_bool_dtype(series) else value
            except ValueError as exc:
                raise ToolExecutionError(f"{column} is numeric, {value} is not a number") from exc
            mask = {
                "==": series == target,
                "!=": series != target,
                ">": series > target,
                ">=": series >= target,
                "<": series < target,
                "<=": series <= target,
            }[op]
        hits = df[mask]
        if hits.empty:
            return "no rows matched"
        return f"{len(hits)} rows matched\n" + hits.head(max(1, min(int(limit), MAX_ROWS))).to_string(index=False)

    @tool
    @safe
    def aggregate(column: str, how: str, group_by: str = "") -> str:
        """Aggregate a column with sum, mean, min, max, count or median, optionally grouped by another column."""
        _col(df, column)
        if how not in HOW:
            raise ToolExecutionError(f"how must be one of {', '.join(sorted(HOW))}")
        if group_by:
            _col(df, group_by)
            out = df.groupby(group_by)[column].agg(how).sort_values(ascending=False).head(MAX_ROWS)
            return out.round(2).to_string()
        return f"{how} of {column}: {getattr(df[column], how)()}"

    return [describe_data, show_rows, filter_rows, aggregate]


class DuckDbQuery:
    """sql over csv files and dataframes. Data is copied into an in memory database, then external
    access is switched off, so a query cannot read other files on disk."""

    def __init__(self, tables: dict[str, Any], max_rows: int = 50):
        try:
            import duckdb
        except ImportError as exc:
            raise ToolExecutionError("install duckdb: pip install 'agentforge[data]'") from exc
        self.max_rows = max_rows
        self.con = duckdb.connect(":memory:")
        for name, source in tables.items():
            if not name.isidentifier():
                raise ToolExecutionError(f"bad table name {name}")
            if isinstance(source, str | Path):
                path = Path(source)
                if not path.is_file():
                    raise ToolExecutionError(f"file not found: {path}")
                self.con.execute(f'create table "{name}" as select * from read_csv_auto(?)', [str(path)])
            else:
                self.con.register("_tmp", source)
                self.con.execute(f'create table "{name}" as select * from _tmp')
                self.con.unregister("_tmp")
        self.con.execute("set enable_external_access = false")
        self.tables = list(tables)

    def schema(self) -> str:
        lines = []
        for name in self.tables:
            cols = self.con.execute(f'describe "{name}"').fetchall()
            lines.append(f"{name}(" + ", ".join(f"{c[0]} {c[1]}" for c in cols) + ")")
        return "\n".join(lines)

    def run(self, sql: str) -> str:
        query = validate_readonly(sql)
        try:
            cur = self.con.execute(query)
            rows = cur.fetchmany(self.max_rows + 1)
            headers = [d[0] for d in cur.description]
        except Exception as exc:  # duckdb has many error classes, the message helps the model fix its query
            raise ToolExecutionError(f"query failed: {str(exc).splitlines()[0][:200]}") from exc
        return format_rows(headers, rows[: self.max_rows]) + (
            "\n(more rows not shown)" if len(rows) > self.max_rows else ""
        )


def duckdb_tools(db: DuckDbQuery) -> list[BaseTool]:
    @tool
    @safe
    def sql_schema() -> str:
        """Show the available tables and their columns."""
        return db.schema()

    @tool
    @safe
    def sql_query(query: str) -> str:
        """Run one read only SELECT query against the tables and return the rows."""
        return db.run(query)

    return [sql_schema, sql_query]

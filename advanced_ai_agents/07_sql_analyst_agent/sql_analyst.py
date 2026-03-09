import re
import sqlite3
from pathlib import Path
from typing import Any, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from agentforge.errors import ToolExecutionError
from agentforge.tools.sql import describe_schema, format_rows, run_query

WRITE = """[sql] Write one sqlite SELECT query that answers the question using only this schema.
Reply with the query in a fenced sql block and nothing else.

Schema:
{schema}

Question: {question}"""

FIX = """[sql-fix] That query failed. Fix it and reply with the corrected query in a fenced sql block only.

Schema:
{schema}

Question: {question}

Query:
{sql}

Error: {error}"""

EXPLAIN = """[explain] Answer the question in plain language from the query result. Quote the numbers exactly.
If the result is empty say so.

Question: {question}

Result:
{result}"""

DEMO = """
create table products (id integer primary key, name text not null, category text not null, price real not null);
create table sales (id integer primary key, product_id integer references products(id), quantity integer not null, region text not null);
insert into products(name, category, price) values
  ('Laptop', 'electronics', 1200), ('Phone', 'electronics', 800), ('Desk', 'furniture', 300), ('Chair', 'furniture', 150);
insert into sales(product_id, quantity, region) values
  (1, 3, 'north'), (1, 2, 'south'), (2, 10, 'north'), (3, 4, 'south'), (4, 8, 'north'), (4, 1, 'south'), (2, 5, 'south');
"""

_fence = re.compile(r"```(?:sql)?\s*\n?(.*?)```", re.DOTALL | re.IGNORECASE)


def create_demo_db(path: str | Path) -> Path:
    path = Path(path)
    if not path.exists():
        conn = sqlite3.connect(path)
        conn.executescript(DEMO)
        conn.commit()
        conn.close()
    return path


def extract_sql(text: str) -> str:
    match = _fence.search(text)
    return (match.group(1) if match else text).strip()


class State(TypedDict, total=False):
    question: str
    schema: str
    sql: str
    columns: list[str]
    rows: list[tuple[Any, ...]]
    error: str
    attempts: int
    answer: str


class SqlAnalyst:
    def __init__(self, llm: BaseChatModel, db_path: str | Path, max_attempts: int = 3, max_rows: int = 50):
        self.llm = llm
        self.db_path = db_path
        self.max_attempts = max_attempts
        self.max_rows = max_rows
        self.graph = self._build()

    def load_schema(self, state: State) -> State:
        return {"schema": describe_schema(self.db_path), "attempts": 0}

    def write(self, state: State) -> State:
        if state.get("error"):
            prompt = FIX.format(
                schema=state["schema"], question=state["question"], sql=state["sql"], error=state["error"]
            )
        else:
            prompt = WRITE.format(schema=state["schema"], question=state["question"])
        return {"sql": extract_sql(str(self.llm.invoke(prompt).content)), "attempts": state["attempts"] + 1}

    def execute(self, state: State) -> State:
        try:
            cols, rows = run_query(self.db_path, state["sql"], limit=self.max_rows)
        except ToolExecutionError as exc:
            return {"error": str(exc)}
        return {"columns": cols, "rows": rows, "error": ""}

    def after_execute(self, state: State) -> str:
        if state.get("error") and state["attempts"] < self.max_attempts:
            return "write"
        return "explain"

    def explain(self, state: State) -> State:
        if state.get("error"):
            return {"answer": f"I could not produce a working query. Last error: {state['error']}"}
        result = format_rows(state["columns"], state["rows"])
        return {
            "answer": str(self.llm.invoke(EXPLAIN.format(question=state["question"], result=result)).content).strip()
        }

    def _build(self):
        g = StateGraph(State)
        for name in ("load_schema", "write", "execute", "explain"):
            g.add_node(name, getattr(self, name))
        g.add_edge(START, "load_schema")
        g.add_edge("load_schema", "write")
        g.add_edge("write", "execute")
        g.add_conditional_edges("execute", self.after_execute, {"write": "write", "explain": "explain"})
        g.add_edge("explain", END)
        return g.compile()

    def ask(self, question: str) -> dict[str, Any]:
        out = self.graph.invoke({"question": question})
        failed = bool(out.get("error"))
        return {
            "answer": out["answer"],
            "sql": out["sql"],
            "columns": [] if failed else out["columns"],
            "rows": [] if failed else [list(r) for r in out["rows"]],
            "attempts": out["attempts"],
        }

"""Upload CSV files, then ask questions in plain language. The model writes SQL, a read only DuckDB
runs it on in memory copies, and the answer comes back with the queries that produced it so you can check the work."""

import io
import re
import threading
from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage

from agentforge.errors import ToolExecutionError
from agentforge.graph import build_react_graph
from agentforge.guardrails import Guard
from agentforge.tools.data import DuckDbQuery, duckdb_tools
from agentforge.tools.math_tools import calculator

SYSTEM = (
    "You are a careful data analyst. Look at the schema first, then write one SELECT query at a time. "
    "Base every number in your answer on query results, and show the key figures. "
    "If the data cannot answer the question, say so. Never make up columns."
)
MAX_CSV_BYTES = 5_000_000
MAX_ROWS = 200_000
MAX_COLUMNS = 100
MAX_TABLES = 10
NAME = re.compile(r"^[a-z][a-z0-9_]{0,40}$")


@dataclass
class Answer:
    answer: str
    queries: list[str] = field(default_factory=list)
    blocked: bool = False


class DataAnalyst:
    def __init__(self, llm: BaseChatModel, guard: Guard | None = None, max_steps: int = 6):
        self.llm, self.guard, self.max_steps = llm, guard or Guard(), max_steps
        self._frames: dict[str, object] = {}
        self._db: DuckDbQuery | None = None
        self._graph = None
        self._lock = threading.Lock()

    def add_dataset(self, name: str, csv_text: str) -> dict[str, object]:
        if not NAME.match(name):
            raise ToolExecutionError(
                "dataset names use lowercase letters, digits and underscores, and start with a letter"
            )
        if len(csv_text.encode()) > MAX_CSV_BYTES:
            raise ToolExecutionError("the csv is bigger than 5 MB")
        try:
            import pandas as pd

            frame = pd.read_csv(io.StringIO(csv_text))
        except ImportError as exc:
            raise ToolExecutionError("install pandas and duckdb: pip install 'agentforge[data]'") from exc
        except Exception as exc:  # pandas raises several parser errors, none are useful to expose raw
            raise ToolExecutionError(f"could not read the csv: {type(exc).__name__}") from exc
        if frame.empty or len(frame) > MAX_ROWS or len(frame.columns) > MAX_COLUMNS:
            raise ToolExecutionError(f"the csv needs 1 to {MAX_ROWS} rows and at most {MAX_COLUMNS} columns")
        frame.columns = [self._clean_column(str(c), i) for i, c in enumerate(frame.columns)]
        with self._lock:
            if name not in self._frames and len(self._frames) >= MAX_TABLES:
                raise ToolExecutionError(f"at most {MAX_TABLES} datasets at a time")
            self._frames[name] = frame
            self._rebuild()
        return {"name": name, "rows": len(frame), "columns": list(frame.columns)}

    @staticmethod
    def _clean_column(name: str, index: int) -> str:
        clean = re.sub(r"\W+", "_", name.strip().lower()).strip("_")
        return clean or f"col_{index}"

    def _rebuild(self) -> None:
        self._db = DuckDbQuery(dict(self._frames))
        self._graph = build_react_graph(self.llm, [*duckdb_tools(self._db), calculator], SYSTEM)

    def remove_dataset(self, name: str) -> bool:
        with self._lock:
            if name not in self._frames:
                return False
            del self._frames[name]
            if self._frames:
                self._rebuild()
            else:
                self._db = self._graph = None
            return True

    def schema(self) -> str:
        return self._db.schema() if self._db else ""

    def ask(self, question: str) -> Answer:
        verdict = self.guard.check_input(question)
        if not verdict.allowed:
            return Answer("I can't help with that request.", blocked=True)
        with self._lock:
            graph = self._graph
        if graph is None:
            raise ToolExecutionError("upload a dataset first")
        result = graph.invoke(
            {"messages": [("human", verdict.text)]}, config={"recursion_limit": self.max_steps * 2 + 1}
        )
        queries = [
            str(tc["args"].get("query", ""))
            for m in result["messages"]
            if isinstance(m, AIMessage)
            for tc in m.tool_calls
            if tc["name"] == "sql_query"
        ]
        return Answer(self.guard.check_output(str(result["messages"][-1].content)).text, queries)

from typing import Any

from langgraph.checkpoint.memory import InMemorySaver


def get_checkpointer(sqlite_path: str | None = None) -> Any:
    """in memory by default, sqlite when the optional package is installed"""
    if sqlite_path:
        try:
            import sqlite3

            from langgraph.checkpoint.sqlite import SqliteSaver

            return SqliteSaver(sqlite3.connect(sqlite_path, check_same_thread=False))
        except ImportError:
            pass
    return InMemorySaver()

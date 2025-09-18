import json
import sqlite3
import threading
from collections.abc import Sequence
from pathlib import Path

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import BaseMessage, message_to_dict, messages_from_dict


class SQLiteChatHistory(BaseChatMessageHistory):
    """chat history kept in sqlite so it survives restarts"""

    _lock = threading.Lock()

    def __init__(self, session_id: str, db_path: str | Path = "chat_history.db"):
        self.session_id = session_id
        self.db_path = str(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=10)

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """create table if not exists messages (
                    id integer primary key autoincrement,
                    session_id text not null,
                    body text not null
                )"""
            )
            conn.execute("create index if not exists idx_messages_session on messages(session_id)")

    @property
    def messages(self) -> list[BaseMessage]:  # type: ignore[override]
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "select body from messages where session_id = ? order by id", (self.session_id,)
            ).fetchall()
        return messages_from_dict([json.loads(r[0]) for r in rows])

    def add_messages(self, messages: Sequence[BaseMessage]) -> None:
        rows = [(self.session_id, json.dumps(message_to_dict(m))) for m in messages]
        with self._lock, self._connect() as conn:
            conn.executemany("insert into messages(session_id, body) values (?, ?)", rows)

    def clear(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("delete from messages where session_id = ?", (self.session_id,))

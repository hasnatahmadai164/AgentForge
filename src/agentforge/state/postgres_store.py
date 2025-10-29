"""Postgres backed chat history, job queue and pgvector search. Uses psycopg 3, one connection per call.
For real traffic put a connection pool (psycopg_pool) in front, the queries stay the same."""

import json
from collections.abc import Sequence
from typing import Any

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import BaseMessage, message_to_dict, messages_from_dict
from langchain_core.retrievers import BaseRetriever

from agentforge.errors import ConfigError
from agentforge.state.protocols import Job


def connect(url: str) -> Any:
    try:
        import psycopg
    except ImportError as exc:
        raise ConfigError("install the postgres extra: pip install 'agentforge[postgres]'") from exc
    return psycopg.connect(url, autocommit=True)


def _ident(name: str) -> str:
    if not name.replace("_", "").isalnum() or name[0].isdigit():
        raise ValueError(f"bad table name {name}")
    return name


class PostgresChatHistory(BaseChatMessageHistory):
    def __init__(self, session_id: str, url: str, table: str = "chat_messages"):
        self.session_id, self.url, self.table = session_id, url, _ident(table)
        with connect(url) as conn:
            conn.execute(
                f"create table if not exists {self.table} (id bigserial primary key, session_id text not null, body jsonb not null)"
            )
            conn.execute(f"create index if not exists idx_{self.table}_session on {self.table}(session_id, id)")

    @property
    def messages(self) -> list[BaseMessage]:  # type: ignore[override]
        with connect(self.url) as conn:
            rows = conn.execute(
                f"select body from {self.table} where session_id = %s order by id", (self.session_id,)
            ).fetchall()
        return messages_from_dict([r[0] for r in rows])

    def add_messages(self, messages: Sequence[BaseMessage]) -> None:
        with connect(self.url) as conn, conn.cursor() as cur:
            cur.executemany(
                f"insert into {self.table} (session_id, body) values (%s, %s)",
                [(self.session_id, json.dumps(message_to_dict(m))) for m in messages],
            )

    def clear(self) -> None:
        with connect(self.url) as conn:
            conn.execute(f"delete from {self.table} where session_id = %s", (self.session_id,))


class PostgresJobQueue:
    """FOR UPDATE SKIP LOCKED lets many workers pull from one table without stepping on each other"""

    def __init__(
        self,
        url: str,
        name: str = "default",
        visibility_timeout: float = 30.0,
        max_attempts: int = 3,
        table: str = "jobs",
    ):
        self.url, self.name, self.table = url, name, _ident(table)
        self.visibility_timeout, self.max_attempts = visibility_timeout, max_attempts
        with connect(url) as conn:
            conn.execute(
                f"""create table if not exists {self.table} (
                    id bigserial primary key, queue text not null, payload jsonb not null,
                    status text not null default 'pending', attempts int not null default 0,
                    locked_until timestamptz, last_error text)"""
            )
            conn.execute(f"create index if not exists idx_{self.table}_pull on {self.table}(queue, status, id)")

    def push(self, payload: dict[str, Any]) -> str:
        with connect(self.url) as conn:
            row = conn.execute(
                f"insert into {self.table} (queue, payload) values (%s, %s) returning id",
                (self.name, json.dumps(payload)),
            ).fetchone()
        return str(row[0])

    def pop(self) -> Job | None:
        with connect(self.url) as conn:
            # a job whose lock ran out is available again, and it is buried once it has used its attempts
            conn.execute(
                f"update {self.table} set status = case when attempts >= %s then 'dead' else 'pending' end "
                f"where queue = %s and status = 'running' and locked_until < now()",
                (self.max_attempts, self.name),
            )
            row = conn.execute(
                f"""update {self.table} set status = 'running', attempts = attempts + 1,
                        locked_until = now() + make_interval(secs => %s)
                    where id = (select id from {self.table} where queue = %s and status = 'pending'
                                order by id for update skip locked limit 1)
                    returning id, payload, attempts""",
                (self.visibility_timeout, self.name),
            ).fetchone()
        return Job(str(row[0]), row[1], row[2]) if row else None

    def ack(self, job_id: str) -> None:
        with connect(self.url) as conn:
            conn.execute(f"delete from {self.table} where id = %s and queue = %s", (int(job_id), self.name))

    def fail(self, job_id: str, error: str) -> None:
        with connect(self.url) as conn:
            conn.execute(
                f"update {self.table} set status = case when attempts >= %s then 'dead' else 'pending' end, "
                f"last_error = %s, locked_until = null where id = %s and queue = %s and status = 'running'",
                (self.max_attempts, error[:500], int(job_id), self.name),
            )

    def size(self) -> int:
        with connect(self.url) as conn:
            return int(
                conn.execute(
                    f"select count(*) from {self.table} where queue = %s and status = 'pending'", (self.name,)
                ).fetchone()[0]
            )

    def dead_jobs(self) -> list[Job]:
        with connect(self.url) as conn:
            rows = conn.execute(
                f"select id, payload, attempts, last_error from {self.table} where queue = %s and status = 'dead' order by id",
                (self.name,),
            ).fetchall()
        return [Job(str(r[0]), r[1], r[2], {"last_error": r[3]}) for r in rows]


def _vector_text(vec: Sequence[float]) -> str:
    return "[" + ",".join(f"{float(x):.8g}" for x in vec) + "]"


class PgVectorStore:
    """document vectors in Postgres with the pgvector extension, searched by cosine distance"""

    def __init__(self, url: str, embeddings: Embeddings, dim: int, table: str = "doc_chunks"):
        self.url, self.embeddings, self.dim, self.table = url, embeddings, dim, _ident(table)
        with connect(url) as conn:
            try:
                conn.execute("create extension if not exists vector")
            except Exception as exc:
                raise ConfigError(
                    "pgvector is not available in this database, use a pgvector image or install the extension"
                ) from exc
            conn.execute(
                f"""create table if not exists {self.table} (
                    id bigserial primary key, content text not null, metadata jsonb not null default '{{}}',
                    embedding vector({int(dim)}) not null)"""
            )

    def add_documents(self, docs: Sequence[Document]) -> int:
        if not docs:
            return 0
        vectors = self.embeddings.embed_documents([d.page_content for d in docs])
        with connect(self.url) as conn, conn.cursor() as cur:
            cur.executemany(
                f"insert into {self.table} (content, metadata, embedding) values (%s, %s, %s::vector)",
                [
                    (d.page_content, json.dumps(d.metadata, default=str), _vector_text(v))
                    for d, v in zip(docs, vectors, strict=True)
                ],
            )
        return len(docs)

    def similarity_search(self, query: str, k: int = 4, source: str | None = None) -> list[Document]:
        vec = _vector_text(self.embeddings.embed_query(query))
        where, args = ("where metadata->>'source' = %s", [source]) if source else ("", [])
        with connect(self.url) as conn:
            rows = conn.execute(
                f"select content, metadata from {self.table} {where} order by embedding <=> %s::vector limit %s",
                [*args, vec, k],
            ).fetchall()
        return [Document(page_content=r[0], metadata=r[1]) for r in rows]

    def delete_source(self, source: str) -> int:
        with connect(self.url) as conn:
            return conn.execute(f"delete from {self.table} where metadata->>'source' = %s", (source,)).rowcount

    def count(self) -> int:
        with connect(self.url) as conn:
            return int(conn.execute(f"select count(*) from {self.table}").fetchone()[0])

    def as_retriever(self, k: int = 4) -> BaseRetriever:
        store = self

        class _Retriever(BaseRetriever):
            def _get_relevant_documents(self, query: str, *, run_manager: Any) -> list[Document]:
                return store.similarity_search(query, k)

        return _Retriever()

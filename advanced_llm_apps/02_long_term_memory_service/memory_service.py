"""Long term memory for assistants. Facts are pulled out of conversations, stored per
user with an embedding, and recalled by similarity on later turns."""

import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from agentforge.utils.ids import new_id
from agentforge.utils.json_utils import extract_json
from agentforge.utils.vectors import cosine

EXTRACT_PROMPT = (
    "Pull out durable facts about the user from the message: preferences, plans, "
    "relationships, constraints, personal details they chose to share. Skip small talk and "
    'anything about the assistant. Reply with json only: {"facts": ["..."]}. '
    "Each fact is one short sentence written in third person. Use an empty list if nothing qualifies."
)

CHAT_PROMPT = (
    "You are a helpful assistant. Known facts about this user:\n{facts}\n"
    "Use them when relevant and never invent facts that are not listed."
)


@dataclass
class Memory:
    id: str
    user_id: str
    text: str
    created: float
    score: float = 0.0


class MemoryStore:
    def __init__(self, embeddings: Embeddings, path: str | Path = ":memory:", dedupe_at: float = 0.92):
        self.embeddings = embeddings
        self.dedupe_at = dedupe_at
        # one shared connection, guarded by a lock, so :memory: works across threads too
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock, self.conn:
            self.conn.execute(
                "create table if not exists memories (id text primary key, user_id text not null,"
                " text text not null, vector text not null, created real not null)"
            )
            self.conn.execute("create index if not exists idx_user on memories(user_id)")

    def add(self, user_id: str, text: str) -> Memory | None:
        """returns None when a near duplicate already exists"""
        vec = self.embeddings.embed_query(text)
        for _, v in self._rows(user_id):
            if cosine(vec, v) >= self.dedupe_at:
                return None
        mem = Memory(new_id("mem_"), user_id, text.strip(), time.time())
        with self.lock, self.conn:
            self.conn.execute(
                "insert into memories values (?, ?, ?, ?, ?)",
                (mem.id, user_id, mem.text, json.dumps(vec), mem.created),
            )
        return mem

    def _rows(self, user_id: str) -> list[tuple[Memory, list[float]]]:
        with self.lock:
            cur = self.conn.execute(
                "select id, user_id, text, vector, created from memories where user_id = ?", (user_id,)
            )
            rows = cur.fetchall()
        return [(Memory(r[0], r[1], r[2], r[4]), json.loads(r[3])) for r in rows]

    def recall(self, user_id: str, query: str, k: int = 5, min_score: float = 0.1) -> list[Memory]:
        qv = self.embeddings.embed_query(query)
        scored = []
        for m, v in self._rows(user_id):
            m.score = cosine(qv, v)
            if m.score >= min_score:
                scored.append(m)
        return sorted(scored, key=lambda m: m.score, reverse=True)[:k]

    def all(self, user_id: str) -> list[Memory]:
        return sorted((m for m, _ in self._rows(user_id)), key=lambda m: m.created)

    def forget(self, user_id: str, memory_id: str) -> bool:
        with self.lock, self.conn:
            cur = self.conn.execute("delete from memories where id = ? and user_id = ?", (memory_id, user_id))
        return cur.rowcount > 0

    def forget_all(self, user_id: str) -> int:
        with self.lock, self.conn:
            cur = self.conn.execute("delete from memories where user_id = ?", (user_id,))
        return cur.rowcount


class MemoryAssistant:
    def __init__(self, llm: BaseChatModel, store: MemoryStore, max_facts_per_turn: int = 5):
        self.llm = llm
        self.store = store
        self.max_facts = max_facts_per_turn

    def extract_facts(self, message: str) -> list[str]:
        reply = self.llm.invoke([SystemMessage(content=EXTRACT_PROMPT), HumanMessage(content=message)])
        try:
            data = extract_json(str(reply.content))
        except ValueError:
            return []
        facts = data.get("facts", []) if isinstance(data, dict) else []
        clean = [f.strip() for f in facts if isinstance(f, str) and 3 < len(f.strip()) < 300]
        return clean[: self.max_facts]

    def chat(self, user_id: str, message: str) -> dict[str, object]:
        recalled = self.store.recall(user_id, message)
        facts = "\n".join(f"- {m.text}" for m in recalled) or "(nothing yet)"
        reply = self.llm.invoke([SystemMessage(content=CHAT_PROMPT.format(facts=facts)), HumanMessage(content=message)])
        # learn after answering so a fact never shadows the question that produced it
        saved = [m.text for f in self.extract_facts(message) if (m := self.store.add(user_id, f))]
        return {"answer": str(reply.content), "recalled": [m.text for m in recalled], "saved": saved}

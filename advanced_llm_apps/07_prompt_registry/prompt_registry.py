"""Prompts as versioned data, not strings buried in code. Supports rollbacks,
variable checks and deterministic A/B splits with outcome tracking."""

import hashlib
import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from agentforge.errors import AgentForgeError

VAR = re.compile(r"\{\{\s*(\w+)\s*\}\}")


class PromptError(AgentForgeError):
    pass


@dataclass
class PromptVersion:
    name: str
    version: int
    template: str
    note: str = ""

    @property
    def variables(self) -> list[str]:
        return sorted(set(VAR.findall(self.template)))

    def render(self, **values: object) -> str:
        missing = [v for v in self.variables if v not in values]
        if missing:
            raise PromptError(f"missing variables: {', '.join(missing)}")
        return VAR.sub(lambda m: str(values[m.group(1)]), self.template)


class PromptRegistry:
    def __init__(self, path: str | Path = ":memory:"):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock, self.conn:
            self.conn.executescript(
                """
                create table if not exists versions (
                    name text, version integer, template text, note text,
                    primary key (name, version));
                create table if not exists active (name text primary key, version integer);
                create table if not exists experiments (
                    name text primary key, a integer, b integer, split_b real);
                create table if not exists outcomes (
                    name text, version integer, success integer);
                """
            )

    def publish(self, name: str, template: str, note: str = "", activate: bool = True) -> PromptVersion:
        if not re.fullmatch(r"[a-z][a-z0-9_.-]{1,63}", name):
            raise PromptError("names are lowercase letters, digits, dot, dash and underscore")
        if not template.strip():
            raise PromptError("template is empty")
        with self.lock, self.conn:
            row = self.conn.execute("select max(version) from versions where name = ?", (name,)).fetchone()
            version = (row[0] or 0) + 1
            self.conn.execute("insert into versions values (?, ?, ?, ?)", (name, version, template, note))
            if activate:
                self.conn.execute("insert or replace into active values (?, ?)", (name, version))
        return PromptVersion(name, version, template, note)

    def get(self, name: str, version: int | None = None) -> PromptVersion:
        with self.lock:
            if version is None:
                row = self.conn.execute("select version from active where name = ?", (name,)).fetchone()
                if not row:
                    raise PromptError(f"no active version of {name}")
                version = row[0]
            row = self.conn.execute(
                "select name, version, template, note from versions where name = ? and version = ?",
                (name, version),
            ).fetchone()
        if not row:
            raise PromptError(f"{name} has no version {version}")
        return PromptVersion(*row)

    def history(self, name: str) -> list[PromptVersion]:
        with self.lock:
            rows = self.conn.execute(
                "select name, version, template, note from versions where name = ? order by version", (name,)
            ).fetchall()
        return [PromptVersion(*r) for r in rows]

    def rollback(self, name: str, version: int) -> PromptVersion:
        found = self.get(name, version)
        with self.lock, self.conn:
            self.conn.execute("insert or replace into active values (?, ?)", (name, version))
        return found

    def names(self) -> list[str]:
        with self.lock:
            return [r[0] for r in self.conn.execute("select distinct name from versions order by name")]

    # ---- experiments

    def start_experiment(self, name: str, version_a: int, version_b: int, split_b: float = 0.5) -> None:
        if not 0 < split_b < 1:
            raise PromptError("split_b must be between 0 and 1")
        self.get(name, version_a)
        self.get(name, version_b)
        with self.lock, self.conn:
            self.conn.execute(
                "insert or replace into experiments values (?, ?, ?, ?)", (name, version_a, version_b, split_b)
            )

    def stop_experiment(self, name: str) -> None:
        with self.lock, self.conn:
            self.conn.execute("delete from experiments where name = ?", (name,))

    def assign(self, name: str, user_key: str) -> PromptVersion:
        """same user always lands in the same arm, so a conversation never flips prompts"""
        with self.lock:
            exp = self.conn.execute("select a, b, split_b from experiments where name = ?", (name,)).fetchone()
        if not exp:
            return self.get(name)
        bucket = int(hashlib.sha256(f"{name}:{user_key}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        return self.get(name, exp[1] if bucket < exp[2] else exp[0])

    def record(self, name: str, version: int, success: bool) -> None:
        with self.lock, self.conn:
            self.conn.execute("insert into outcomes values (?, ?, ?)", (name, version, int(success)))

    def results(self, name: str) -> dict[int, dict[str, float | int]]:
        with self.lock:
            rows = self.conn.execute(
                "select version, count(*), sum(success) from outcomes where name = ? group by version", (name,)
            ).fetchall()
        return {v: {"n": n, "successes": s, "rate": round(s / n, 3)} for v, n, s in rows}

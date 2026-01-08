import json
import os
import threading
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from agentforge.utils.ids import new_id


class NoteStore:
    """notes in a json file, small enough to read in one go, locked so tool calls do not race"""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _read(self) -> list[dict[str, str]]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, notes: list[dict[str, str]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(notes, indent=2), encoding="utf-8")

    def add(self, title: str, body: str) -> dict[str, str]:
        note = {"id": new_id("note"), "title": title.strip(), "body": body.strip()}
        with self._lock:
            notes = self._read()
            notes.append(note)
            self._write(notes)
        return note

    def all(self) -> list[dict[str, str]]:
        with self._lock:
            return self._read()

    def search(self, query: str) -> list[dict[str, str]]:
        q = query.lower()
        return [n for n in self.all() if q in n["title"].lower() or q in n["body"].lower()]

    def delete(self, note_id: str) -> bool:
        with self._lock:
            notes = self._read()
            kept = [n for n in notes if n["id"] != note_id]
            if len(kept) == len(notes):
                return False
            self._write(kept)
            return True


def build_server(store: NoteStore) -> FastMCP:
    mcp = FastMCP("notes")

    @mcp.tool()
    def add_note(title: str, body: str) -> dict[str, str]:
        """Save a note and return it with its new id."""
        if not title.strip():
            raise ValueError("title cannot be empty")
        return store.add(title, body)

    @mcp.tool()
    def list_notes() -> list[dict[str, str]]:
        """List every saved note."""
        return store.all()

    @mcp.tool()
    def search_notes(query: str) -> list[dict[str, str]]:
        """Find notes whose title or body contains the query text."""
        return store.search(query)

    @mcp.tool()
    def delete_note(note_id: str) -> str:
        """Delete a note by id."""
        return "deleted" if store.delete(note_id) else "not found"

    return mcp


def main() -> None:
    path = os.environ.get("NOTES_FILE", "notes.json")
    # stdio transport, the client starts this process and talks over stdin and stdout
    build_server(NoteStore(path)).run()


if __name__ == "__main__":
    main()

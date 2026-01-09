import json
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from notes_server import NoteStore, build_server

SERVER = Path(__file__).resolve().parents[1] / "notes_server.py"


def test_store_add_search_delete(tmp_path):
    store = NoteStore(tmp_path / "n.json")
    a = store.add("Groceries", "milk and eggs")
    store.add("Work", "write the report")
    assert [n["title"] for n in store.search("EGGS")] == ["Groceries"]
    assert store.delete(a["id"]) and not store.delete(a["id"])
    assert len(store.all()) == 1


async def test_server_lists_expected_tools(tmp_path):
    mcp = build_server(NoteStore(tmp_path / "n.json"))
    names = {t.name for t in await mcp.list_tools()}
    assert names == {"add_note", "list_notes", "search_notes", "delete_note"}


async def test_tool_validation_error_is_surfaced(tmp_path):
    mcp = build_server(NoteStore(tmp_path / "n.json"))
    with pytest.raises(Exception, match="title cannot be empty"):
        await mcp.call_tool("add_note", {"title": "  ", "body": "x"})


async def test_real_stdio_roundtrip(tmp_path):
    notes_file = tmp_path / "notes.json"
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env={"NOTES_FILE": str(notes_file)})
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        result = await session.call_tool("add_note", {"title": "hello", "body": "from a real client"})
        assert not result.isError
    saved = json.loads(notes_file.read_text())
    assert saved[0]["title"] == "hello"

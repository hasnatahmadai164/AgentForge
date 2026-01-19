import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from multi_agent import NOTES_SERVER, ROLE_SCOPES, SQL_SERVER, MultiServerAgent, ServerSpec, in_scope
from multi_agent_api import app, get_agent

from agentforge.llm.fake import FakeChatModel


def make_agent(tmp_path, replies=("ok",)):
    specs = [
        ServerSpec("notes", NOTES_SERVER, {"NOTES_FILE": str(tmp_path / "n.json")}),
        ServerSpec("sql", SQL_SERVER, {"SQL_DB": str(tmp_path / "d.db")}),
    ]
    return MultiServerAgent(FakeChatModel.scripted(list(replies)), specs)


def test_scope_patterns():
    assert in_scope("sql__run_select", ["sql__*"])
    assert not in_scope("notes__add_note", ["notes__list_notes", "sql__*"])
    assert in_scope("anything", ROLE_SCOPES["admin"])


async def test_tools_are_prefixed_and_scoped_by_role(tmp_path):
    agent = make_agent(tmp_path)
    reader = {t.name for t in await agent.tools_for("reader")}
    admin = {t.name for t in await agent.tools_for("admin")}
    assert "notes__add_note" not in reader and "notes__search_notes" in reader
    assert {"notes__add_note", "notes__delete_note", "sql__run_select", "sql__get_schema"} <= admin


async def test_unknown_role_is_rejected(tmp_path):
    with pytest.raises(PermissionError):
        await make_agent(tmp_path).tools_for("root")


async def test_prefixed_tool_still_reaches_the_right_server(tmp_path):
    call = AIMessage(
        content="", tool_calls=[{"name": "notes__add_note", "args": {"title": "t", "body": "b"}, "id": "1"}]
    )
    agent = make_agent(tmp_path, [call, "done"])
    assert await agent.ask("save a note", role="admin") == "done"
    assert json.loads((tmp_path / "n.json").read_text())[0]["title"] == "t"


async def test_two_servers_in_one_conversation(tmp_path):
    first = AIMessage(
        content="",
        tool_calls=[{"name": "sql__run_select", "args": {"sql": "select count(*) as n from customers"}, "id": "a"}],
    )
    agent = make_agent(tmp_path, [first, "there are 4 customers"])
    assert "4" in await agent.ask("how many customers?", role="reader")
    tool_msg = [m for m in agent.llm.calls[1] if m.type == "tool"][0]
    assert "4" in str(tool_msg.content)


def test_api_scopes(tmp_path):
    agent = make_agent(tmp_path)
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    assert "notes__add_note" not in client.get("/multi/tools", params={"role": "reader"}).json()
    assert "notes__add_note" in client.get("/multi/tools", params={"role": "editor"}).json()
    assert client.get("/multi/tools", params={"role": "root"}).status_code == 422
    app.dependency_overrides.clear()

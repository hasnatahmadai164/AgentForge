import json

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from mcp_agent import NOTES_SERVER, McpAgent, stdio_server
from mcp_agent_api import app, get_agent

from agentforge.llm.fake import FakeChatModel


def servers(tmp_path):
    return {"notes": stdio_server(NOTES_SERVER, {"NOTES_FILE": str(tmp_path / "notes.json")})}


async def test_agent_discovers_tools_from_server(tmp_path):
    agent = McpAgent(FakeChatModel.scripted(["x"]), servers(tmp_path))
    assert {"add_note", "search_notes"} <= set(await agent.tool_names())


async def test_agent_saves_note_through_real_mcp_server(tmp_path):
    call = AIMessage(
        content="", tool_calls=[{"name": "add_note", "args": {"title": "idea", "body": "ship it"}, "id": "c1"}]
    )
    llm = FakeChatModel.scripted([call, "Saved your note."])
    agent = McpAgent(llm, servers(tmp_path))
    assert await agent.ask("remember: ship it") == "Saved your note."
    saved = json.loads((tmp_path / "notes.json").read_text())
    assert saved[0]["title"] == "idea"
    tool_msg = [m for m in llm.calls[1] if m.type == "tool"][0]
    assert "idea" in str(tool_msg.content)


def test_api_lists_tools(tmp_path):
    agent = McpAgent(FakeChatModel.scripted(["x"]), servers(tmp_path))
    app.dependency_overrides[get_agent] = lambda: agent
    res = TestClient(app).get("/mcp-agent/tools")
    assert "add_note" in res.json()
    app.dependency_overrides.clear()

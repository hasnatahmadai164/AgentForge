import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from toolbox_agent import SAFE_DEFAULT, Toolbox
from toolbox_agent_api import app, get_toolbox

from agentforge.errors import ToolExecutionError
from agentforge.llm.fake import FakeChatModel


def call(name, args, id="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


def box(replies, **kw):
    return Toolbox(FakeChatModel.scripted(replies), env={}, **kw)


def test_agent_uses_a_catalog_tool():
    b = box([call("calculate_tip", {"bill": 80, "tip_percent": 20, "people": 4}), "Each person pays 24.00."])
    out = b.run("split an 80 dollar bill with a 20 percent tip between 4")
    assert out.steps[0].tool == "calculate_tip" and "pays 24.00" in out.steps[0].result
    assert out.answer == "Each person pays 24.00."
    assert "calculate_tip" in out.tools_offered


def test_request_can_narrow_the_tool_list():
    out = box(["ok"]).run("hi", tools=["calculator"])
    assert out.tools_offered == ["calculator", "current_time"]


def test_request_cannot_enable_tools_the_server_did_not_allow():
    with pytest.raises(ToolExecutionError, match="not enabled on this server: email"):
        box(["ok"]).run("send mail", tools=["email"])


def test_server_allowlist_must_exist_in_the_catalog():
    with pytest.raises(ValueError, match="not in the catalog"):
        Toolbox(FakeChatModel.scripted(["x"]), allowed={"teleport"})


def test_dangerous_tools_are_not_in_the_default_set():
    assert not {"email", "zoom", "browser", "image", "duckdb", "dataframe"} & SAFE_DEFAULT


def test_tools_that_are_not_ready_are_skipped_by_default():
    b = box(["ok"], allowed={"calculator", "tavily"})
    assert b.run("hi").tools_offered == ["calculator", "current_time"]
    with pytest.raises(ToolExecutionError, match="needs TAVILY_API_KEY"):
        b.run("hi", tools=["tavily"])


def test_step_limit_stops_a_loop():
    b = box([call("calculator", {"expression": "1+1"})], max_steps=2)
    out = b.run("keep going")
    assert out.stopped_early and "stopped after 2 steps" in out.answer


def test_api():
    b = box([call("unit_convert", {"value": 1, "from_unit": "km", "to_unit": "mi"}), "About 0.62 miles."])
    app.dependency_overrides[get_toolbox] = lambda: b
    client = TestClient(app)
    listed = client.get("/toolbox/tools").json()
    assert any(t["name"] == "weather" and t["status"] == "ready" for t in listed)
    body = client.post("/toolbox/run", json={"message": "how many miles is a km?"}).json()
    assert body["answer"] == "About 0.62 miles." and body["steps"][0]["tool"] == "unit_convert"
    assert client.post("/toolbox/run", json={"message": "x", "tools": ["email"]}).status_code == 422
    assert client.post("/toolbox/run", json={"message": ""}).status_code == 422
    app.dependency_overrides.clear()

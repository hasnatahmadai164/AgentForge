from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from tool_agent import ToolAgent, unit_convert
from tool_agent_api import app, get_agent

from agentforge.llm.fake import FakeChatModel


def call(name, args, id="t1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


def test_unit_convert():
    assert unit_convert.invoke({"value": 10, "from_unit": "km", "to_unit": "mi"}) == "6.21"
    assert unit_convert.invoke({"value": 100, "from_unit": "c", "to_unit": "f"}) == "212.00"
    assert unit_convert.invoke({"value": 1, "from_unit": "x", "to_unit": "y"}).startswith("error")


def test_agent_records_steps():
    llm = FakeChatModel.scripted([call("calculator", {"expression": "12*12"}), "144"])
    run = ToolAgent(llm).ask("what is 12 squared?")
    assert run.answer == "144"
    assert [(s.tool, s.result) for s in run.steps] == [("calculator", "144")]


def test_steps_only_cover_current_turn():
    llm = FakeChatModel.scripted([call("calculator", {"expression": "1+1"}), "2", "just chatting"])
    agent = ToolAgent(llm)
    agent.ask("1+1?", thread_id="x")
    assert agent.ask("thanks", thread_id="x").steps == []


def test_step_limit_stops_runaway_agent():
    llm = FakeChatModel.scripted([call("word_count", {"text": "a b"})])
    run = ToolAgent(llm, max_steps=2).ask("loop forever")
    assert "stopped after 2" in run.answer


def test_api_returns_trace():
    llm = FakeChatModel.scripted([call("word_count", {"text": "one two three"}), "three words"])
    agent = ToolAgent(llm)
    app.dependency_overrides[get_agent] = lambda: agent
    body = TestClient(app).post("/agent/ask", json={"message": "count"}).json()
    assert body["answer"] == "three words"
    assert body["steps"][0] == {"tool": "word_count", "args": {"text": "one two three"}, "result": "3"}
    app.dependency_overrides.clear()

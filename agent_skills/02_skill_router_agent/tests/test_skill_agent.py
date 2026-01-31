from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from skill_agent import SkillAgent, make_skill_tools
from skill_agent_api import app, get_agent
from skill_loader import DEFAULT_LIBRARY, SkillRegistry

from agentforge.llm.fake import FakeChatModel


def registry():
    return SkillRegistry.discover(DEFAULT_LIBRARY)


def call(name, args, id="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


def test_system_prompt_has_catalog_but_no_skill_bodies():
    llm = FakeChatModel.scripted(["hi"])
    SkillAgent(llm, registry()).ask("hello")
    system = str(llm.calls[0][0].content)
    assert "meeting-notes:" in system
    assert "Read the whole transcript" not in system


def test_agent_loads_skill_on_demand():
    llm = FakeChatModel.scripted([call("load_skill", {"name": "meeting-notes"}), "## Summary ..."])
    out = SkillAgent(llm, registry()).ask("make minutes from this transcript: ...")
    assert out.startswith("## Summary")
    tool_msg = [m for m in llm.calls[1] if m.type == "tool"][0]
    assert "Read the whole transcript" in str(tool_msg.content)


def test_load_skill_lists_bundled_files():
    load_skill = make_skill_tools(registry())[0]
    text = load_skill.invoke({"name": "csv-profiler"})
    assert "scripts/profile_csv.py" in text


def test_unknown_skill_gives_helpful_error():
    load_skill = make_skill_tools(registry())[0]
    text = load_skill.invoke({"name": "does-not-exist"})
    assert text.startswith("error") and "meeting-notes" in text


def test_read_skill_file_is_confined_to_the_skill():
    read_file = make_skill_tools(registry())[1]
    assert "Correctness" in read_file.invoke({"name": "code-review", "path": "references/checklist.md"})
    assert read_file.invoke({"name": "code-review", "path": "../meeting-notes/SKILL.md"}).startswith("error")


def test_api():
    agent = SkillAgent(FakeChatModel.scripted(["done"]), registry())
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    assert "sql-helper" in client.get("/skill-agent/catalog").json()
    assert client.post("/skill-agent/ask", json={"message": "hi"}).json()["answer"] == "done"
    app.dependency_overrides.clear()

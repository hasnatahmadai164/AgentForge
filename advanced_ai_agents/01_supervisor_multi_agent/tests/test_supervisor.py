import json

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from supervisor import SupervisorTeam
from supervisor_api import app, get_team

from agentforge.llm.fake import FakeChatModel


def team_llm(routes, worker_text="worker output"):
    """supervisor prompts pop the next prepared route, anything else is a worker turn"""
    queue = list(routes)

    def responder(messages):
        blob = "\n".join(str(m.content) for m in messages)
        if "[supervisor]" in blob:
            nxt = queue.pop(0) if queue else "FINISH"
            return json.dumps({"next": nxt, "reason": f"because {nxt}"})
        return worker_text

    return FakeChatModel(responder=responder)


def test_routes_through_workers_then_finishes():
    team = SupervisorTeam(team_llm(["researcher", "writer", "FINISH"]))
    out = team.run("explain tides")
    assert [line.split(":")[0] for line in out["log"]] == ["researcher", "writer", "FINISH"]
    assert out["steps"] == 3 and out["answer"] == "worker output"


def test_unknown_worker_name_ends_the_run():
    out = SupervisorTeam(team_llm(["intern"])).run("anything")
    assert out["log"][0].startswith("FINISH") and out["steps"] == 1


def test_step_limit_stops_a_looping_supervisor():
    team = SupervisorTeam(team_llm(["researcher"] * 20), max_steps=3)
    out = team.run("never ends")
    assert out["steps"] == 3 and out["log"][-1].startswith("step limit")


def test_analyst_uses_calculator_tool():
    calc = AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "6*7"}, "id": "t"}])
    seen = {"calls": 0}

    def responder(messages):
        blob = "\n".join(str(m.content) for m in messages)
        if "[supervisor]" in blob:
            seen["calls"] += 1
            return json.dumps({"next": "analyst" if seen["calls"] == 1 else "FINISH", "reason": "math"})
        if any(m.type == "tool" for m in messages):
            return "the result is 42"
        return calc

    out = SupervisorTeam(FakeChatModel(responder=responder)).run("what is 6 times 7?")
    assert out["answer"] == "the result is 42"


def test_api():
    app.dependency_overrides[get_team] = lambda: SupervisorTeam(team_llm(["writer", "FINISH"], "final text"))
    client = TestClient(app)
    assert client.post("/team/run", json={"message": "write something"}).json()["answer"] == "final text"
    assert {m["name"] for m in client.get("/team/members").json()} == {"researcher", "analyst", "writer"}
    app.dependency_overrides.clear()

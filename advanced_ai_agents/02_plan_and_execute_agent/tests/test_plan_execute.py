import json

from fastapi.testclient import TestClient
from plan_execute import PlanExecuteAgent
from plan_execute_api import app, get_agent

from agentforge.llm.fake import FakeChatModel


def scripted(planner, replanners, step_text="step done"):
    replies = list(replanners)

    def responder(messages):
        blob = "\n".join(str(m.content) for m in messages)
        if "[planner]" in blob:
            return json.dumps({"steps": planner})
        if "[replanner]" in blob:
            return json.dumps(replies.pop(0))
        return step_text

    return FakeChatModel(responder=responder)


def test_runs_every_step_then_finishes():
    llm = scripted(["find x", "add one"], [{"action": "continue"}, {"action": "finish", "answer": "all done"}])
    out = PlanExecuteAgent(llm).run("compute something")
    assert out["answer"] == "all done" and [s["step"] for s in out["steps"]] == ["find x", "add one"]


def test_finish_early_skips_remaining_steps():
    llm = scripted(["a", "b", "c"], [{"action": "finish", "answer": "early answer"}])
    out = PlanExecuteAgent(llm).run("objective text")
    assert out["answer"] == "early answer" and len(out["steps"]) == 1


def test_replan_replaces_remaining_steps():
    llm = scripted(
        ["bad idea", "never runs"],
        [{"action": "replan", "new_steps": ["better idea"]}, {"action": "finish", "answer": "ok"}],
    )
    out = PlanExecuteAgent(llm).run("objective text")
    assert [s["step"] for s in out["steps"]] == ["bad idea", "better idea"]


def test_last_step_with_continue_uses_step_result_as_answer():
    llm = scripted(["only step"], [{"action": "continue"}], step_text="the final result")
    assert PlanExecuteAgent(llm).run("objective text")["answer"] == "the final result"


def test_iteration_cap_prevents_endless_replanning():
    llm = scripted(["s"], [{"action": "replan", "new_steps": ["again"]}] * 10)
    out = PlanExecuteAgent(llm, max_iterations=3).run("objective text")
    assert out["answer"].startswith("Stopped after 3 steps") and len(out["steps"]) == 3


def test_api():
    app.dependency_overrides[get_agent] = lambda: PlanExecuteAgent(
        scripted(["one"], [{"action": "finish", "answer": "42"}])
    )
    res = TestClient(app).post("/plan/run", json={"objective": "find the answer"})
    assert res.json()["answer"] == "42"
    app.dependency_overrides.clear()

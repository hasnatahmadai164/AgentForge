import pytest
from approval_agent import ApprovalAgent, Backend
from approval_agent_api import app, get_agent
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agentforge.llm.fake import FakeChatModel


def call(name, args, id="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


def make(replies):
    backend = Backend()
    return ApprovalAgent(FakeChatModel.scripted(replies), backend), backend


def test_safe_tools_run_without_asking():
    agent, _ = make([call("lookup_order", {"order_id": "A100"}), "Your order total is 59."])
    out = agent.start("what is in order A100?")
    assert out["status"] == "done" and "59" in out["answer"]


def test_refund_waits_for_approval_and_then_executes():
    agent, backend = make([call("issue_refund", {"order_id": "A100", "amount": 59.0}), "Refund issued."])
    first = agent.start("please refund A100")
    assert first["status"] == "awaiting_approval"
    assert first["pending"][0]["tool"] == "issue_refund"
    assert backend.orders["A100"]["refunded"] is False  # nothing happened yet
    done = agent.decide(first["run_id"], approve=True)
    assert done["status"] == "done" and backend.orders["A100"]["refunded"] is True


def test_rejection_is_reported_back_to_the_model():
    agent, backend = make([call("issue_refund", {"order_id": "A100", "amount": 59.0}), "I could not refund this."])
    first = agent.start("refund A100")
    done = agent.decide(first["run_id"], approve=False, reason="outside policy")
    assert backend.orders["A100"]["refunded"] is False
    tool_msg = [m for m in agent.model.calls[1] if m.type == "tool"][0]
    assert "rejected" in str(tool_msg.content) and "outside policy" in str(tool_msg.content)
    assert done["answer"] == "I could not refund this."


def test_reviewer_can_edit_arguments():
    agent, backend = make([call("issue_refund", {"order_id": "B200", "amount": 240.0}), "Partial refund done."])
    first = agent.start("refund B200 fully")
    agent.decide(first["run_id"], approve=True, edited_args={"order_id": "B200", "amount": 100.0})
    tool_msg = [m for m in agent.model.calls[1] if m.type == "tool"][0]
    assert "refunded 100.0" in str(tool_msg.content)


def test_two_sensitive_calls_in_one_turn_ask_in_order():
    both = AIMessage(
        content="",
        tool_calls=[
            {"name": "issue_refund", "args": {"order_id": "A100", "amount": 59.0}, "id": "r1"},
            {"name": "delete_account", "args": {"customer": "ada"}, "id": "d1"},
        ],
    )
    agent, backend = make([both, "done"])
    step = agent.start("refund and delete")
    assert step["pending"][0]["tool"] == "issue_refund"
    step = agent.decide(step["run_id"], approve=True)
    assert step["status"] == "awaiting_approval" and step["pending"][0]["tool"] == "delete_account"
    assert backend.deleted == []
    agent.decide(step["run_id"], approve=False)
    assert backend.deleted == [] and backend.orders["A100"]["refunded"] is True


def test_deciding_on_unknown_or_finished_run_fails():
    agent, _ = make([call("lookup_order", {"order_id": "A100"}), "ok"])
    out = agent.start("look it up")
    with pytest.raises(KeyError):
        agent.decide(out["run_id"], approve=True)
    with pytest.raises(KeyError):
        agent.decide("run_missing", approve=True)


def test_api_flow():
    agent, _ = make([call("delete_account", {"customer": "ada"}), "Account removed."])
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    started = client.post("/runs", json={"message": "delete ada's account"}).json()
    assert started["status"] == "awaiting_approval"
    res = client.post(f"/runs/{started['run_id']}/decision", json={"approve": True}).json()
    assert res["status"] == "done"
    assert client.post("/runs/nope/decision", json={"approve": True}).status_code == 404
    app.dependency_overrides.clear()

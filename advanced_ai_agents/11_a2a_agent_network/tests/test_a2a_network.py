import time

import pytest
from a2a import types as t
from a2a_network import (
    A2AClient,
    A2AError,
    A2AServer,
    Orchestrator,
    build_card,
    llm_handler,
    math_handler,
    message_text,
    text_message,
)
from a2a_network_api import app, get_orchestrator, get_servers
from fastapi.testclient import TestClient
from google.protobuf.json_format import MessageToDict, ParseDict
from langchain_core.messages import AIMessage

from agentforge.llm.fake import FakeChatModel


def server(handler=lambda text: f"echo: {text}", url="http://agent.test/"):
    return A2AServer(build_card("Echo", "Repeats things.", url, [("echo", "Echo", "Says it back")]), handler)


def rpc(srv, method, params, rid=1):
    return srv.handle_rpc({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})


def user_msg(text, **kw):
    return MessageToDict(text_message(text, t.Role.ROLE_USER, **kw))


def test_card_is_valid_a2a():
    card = server().card_json()
    parsed = ParseDict(card, t.AgentCard())
    assert parsed.name == "Echo" and parsed.skills[0].id == "echo"
    assert card["supportedInterfaces"][0]["protocolBinding"] == "JSONRPC"


def test_send_message_returns_a_completed_task():
    out = rpc(server(), "SendMessage", {"message": user_msg("hello")})
    task = out["result"]["task"]
    assert out["id"] == 1 and task["status"]["state"] == "TASK_STATE_COMPLETED"
    assert task["status"]["message"]["parts"][0]["text"] == "echo: hello"
    assert task["artifacts"][0]["parts"][0]["text"] == "echo: hello"
    # the whole task must parse as the sdk's own Task type
    ParseDict(task, t.Task())


def test_context_id_is_kept_and_created_when_missing():
    srv = server()
    first = rpc(srv, "SendMessage", {"message": user_msg("a")})["result"]["task"]
    second = rpc(srv, "SendMessage", {"message": user_msg("b", context_id=first["contextId"])})["result"]["task"]
    assert first["contextId"] and second["contextId"] == first["contextId"]
    assert first["id"] != second["id"]


def test_get_task_and_unknown_task():
    srv = server()
    task = rpc(srv, "SendMessage", {"message": user_msg("hi")})["result"]["task"]
    got = rpc(srv, "GetTask", {"id": task["id"]})["result"]
    assert got["id"] == task["id"] and len(got["history"]) == 1
    assert rpc(srv, "GetTask", {"id": task["id"], "historyLength": 0})["result"]["id"] == task["id"]
    err = rpc(srv, "GetTask", {"id": "nope"})["error"]
    assert err["code"] == -32001


def test_failing_handler_marks_task_failed_without_leaking_details():
    def boom(text):
        raise RuntimeError("secret internal detail")

    task = rpc(server(boom), "SendMessage", {"message": user_msg("x")})["result"]["task"]
    assert task["status"]["state"] == "TASK_STATE_FAILED"
    assert "RuntimeError" in task["status"]["message"]["parts"][0]["text"]
    assert "secret" not in str(task)


def test_cancel_a_running_task_and_the_worker_cannot_undo_it():
    release = []

    def slow(text):
        while not release:
            time.sleep(0.01)
        return "late answer"

    srv = server(slow)
    params = {"message": user_msg("work"), "configuration": {"returnImmediately": True}}
    task = rpc(srv, "SendMessage", params)["result"]["task"]
    assert task["status"]["state"] in {"TASK_STATE_SUBMITTED", "TASK_STATE_WORKING"}
    canceled = rpc(srv, "CancelTask", {"id": task["id"]})["result"]
    assert canceled["status"]["state"] == "TASK_STATE_CANCELED"
    release.append(1)
    time.sleep(0.1)
    assert rpc(srv, "GetTask", {"id": task["id"]})["result"]["status"]["state"] == "TASK_STATE_CANCELED"


def test_finished_task_cannot_be_canceled():
    srv = server()
    task = rpc(srv, "SendMessage", {"message": user_msg("hi")})["result"]["task"]
    assert rpc(srv, "CancelTask", {"id": task["id"]})["error"]["code"] == -32002


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"jsonrpc": "1.0", "id": 1, "method": "SendMessage"}, -32600),
        ({"jsonrpc": "2.0", "id": 1}, -32600),
        ("not an object", -32600),
        ({"jsonrpc": "2.0", "id": 1, "method": "Nope", "params": {}}, -32601),
        ({"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": []}, -32602),
        ({"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": {"bogus": 1}}}, -32602),
        (
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "SendMessage",
                "params": {"message": {"role": "ROLE_AGENT", "parts": [{"text": "x"}]}},
            },
            -32602,
        ),
        (
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "SendMessage",
                "params": {"message": {"role": "ROLE_USER", "parts": [{"text": "  "}]}},
            },
            -32602,
        ),
    ],
)
def test_bad_requests_get_json_rpc_errors(body, code):
    assert server().handle_rpc(body)["error"]["code"] == code


def test_invalid_json_is_a_parse_error():
    assert server().handle_raw(b"{oops")["error"]["code"] == -32700


def test_task_store_is_bounded():
    srv = A2AServer(server().card, lambda text: "ok", max_tasks=3)
    ids = [rpc(srv, "SendMessage", {"message": user_msg(str(i))})["result"]["task"]["id"] for i in range(5)]
    assert rpc(srv, "GetTask", {"id": ids[0]})["error"]["code"] == -32001
    assert "result" in rpc(srv, "GetTask", {"id": ids[-1]})


def test_message_text_joins_text_parts():
    msg = t.Message(parts=[t.Part(text="a"), t.Part(url="http://x/y"), t.Part(text="b")])
    assert message_text(msg) == "a\nb"


# the app, with two agents and the orchestrator all in one process


def app_client(llm):
    servers = {
        "math": A2AServer(
            build_card(
                "Math Agent",
                "Solves arithmetic.",
                "http://testserver/agents/math/",
                [("calc", "Calculate", "arithmetic")],
            ),
            math_handler(llm),
        ),
        "writer": A2AServer(
            build_card(
                "Writer Agent",
                "Writes short texts.",
                "http://testserver/agents/writer/",
                [("write", "Write", "drafts")],
            ),
            llm_handler(llm, "writer"),
        ),
    }
    app.dependency_overrides[get_servers] = lambda: servers
    return TestClient(app)


def test_client_discovers_and_calls_an_agent_over_http():
    http = app_client(FakeChatModel.scripted(["a written text"]))
    client = A2AClient("http://testserver/agents/writer", http=http)
    assert client.card().name == "Writer Agent"
    result = client.send("write a greeting")
    assert result.ok and result.text == "a written text"
    assert client.get(result.task_id).state == "TASK_STATE_COMPLETED"
    with pytest.raises(A2AError) as err:
        client.cancel(result.task_id)
    assert err.value.code == -32002
    app.dependency_overrides.clear()


def test_orchestrator_routes_to_the_right_agent():
    calc_call = AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "12*12"}, "id": "c1"}])
    router_llm = FakeChatModel.scripted(['{"agent": "Math Agent"}'])
    worker_llm = FakeChatModel.scripted([calc_call, "12 times 12 is 144"])
    http = app_client(worker_llm)
    orch = Orchestrator(
        router_llm,
        [
            A2AClient("http://testserver/agents/math", http=http),
            A2AClient("http://testserver/agents/writer", http=http),
        ],
    )
    assert orch.discover() == ["Math Agent", "Writer Agent"]
    out = orch.handle("what is 12 times 12?")
    assert out.agent == "Math Agent" and "144" in out.answer and out.task_state == "TASK_STATE_COMPLETED"
    app.dependency_overrides.clear()


def test_orchestrator_ignores_invented_agents_and_none():
    http = app_client(FakeChatModel.scripted(["x"]))
    clients = [A2AClient("http://testserver/agents/math", http=http)]
    assert Orchestrator(FakeChatModel.scripted(['{"agent": "Evil Agent"}']), clients).handle("hi").agent is None
    assert Orchestrator(FakeChatModel.scripted(['{"agent": "none"}']), clients).handle("hi").agent is None
    assert Orchestrator(FakeChatModel.scripted(["not json"]), clients).handle("hi").agent is None
    app.dependency_overrides.clear()


def test_orchestrator_survives_a_down_agent():
    http = app_client(FakeChatModel.scripted(["x"]))
    dead = A2AClient("http://nowhere.invalid/agents/x", http=TestClient(app, base_url="http://elsewhere"))
    good = A2AClient("http://testserver/agents/writer", http=http)
    orch = Orchestrator(FakeChatModel.scripted(['{"agent": "Writer Agent"}']), [dead, good])
    assert orch.discover() == ["Writer Agent"]
    app.dependency_overrides.clear()


def test_api_key_protects_rpc_but_not_the_card(monkeypatch):
    from agentforge.config import get_settings

    monkeypatch.setenv("AGENTFORGE_API_KEYS", "k1")
    get_settings.cache_clear()
    try:
        http = app_client(FakeChatModel.scripted(["ok"]))
        assert http.get("/agents/writer/.well-known/agent-card.json").status_code == 200
        assert A2AClient("http://testserver/agents/writer", http=http).card().name == "Writer Agent"
        with pytest.raises(A2AError):
            A2AClient("http://testserver/agents/writer", http=http).send("hi")
        assert A2AClient("http://testserver/agents/writer", http=http, api_key="k1").send("hi").ok
    finally:
        get_settings.cache_clear()
        app.dependency_overrides.clear()


def test_orchestrate_route():
    http = app_client(FakeChatModel.scripted(["draft text"]))
    orch = Orchestrator(
        FakeChatModel.scripted(['{"agent": "Writer Agent"}']), [A2AClient("http://testserver/agents/writer", http=http)]
    )
    app.dependency_overrides[get_orchestrator] = lambda: orch
    body = http.post("/orchestrate", json={"request": "write something"}).json()
    assert body["agent"] == "Writer Agent" and body["answer"] == "draft text"
    assert http.post("/orchestrate", json={"request": ""}).status_code == 422
    app.dependency_overrides.clear()

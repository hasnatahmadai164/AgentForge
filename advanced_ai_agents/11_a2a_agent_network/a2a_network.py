"""Agents that talk to other agents over the A2A protocol (JSON-RPC binding, protocol 1.0).
This is a small server and client written for learning. Every message is built or checked with the
official a2a-sdk types, so what goes over the wire is the real format. Only a few methods are supported:
SendMessage, GetTask and CancelTask, and tasks are kept in memory."""

import json
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from a2a import types as t
from a2a.utils.constants import (
    AGENT_CARD_WELL_KNOWN_PATH,
    PROTOCOL_VERSION_CURRENT,
    TERMINAL_TASK_STATES,
    VERSION_HEADER,
)
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.message import Message as ProtoMessage
from google.protobuf.timestamp_pb2 import Timestamp
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.utils.json_utils import extract_json

# json-rpc and a2a error codes
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603
TASK_NOT_FOUND, TASK_NOT_CANCELABLE = -32001, -32002

Handler = Callable[[str], str]


class RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def _now() -> Timestamp:
    ts = Timestamp()
    ts.GetCurrentTime()
    return ts


def text_message(text: str, role: Any = t.Role.ROLE_AGENT, context_id: str = "", task_id: str = "") -> t.Message:
    return t.Message(
        message_id=uuid.uuid4().hex,
        context_id=context_id,
        task_id=task_id,
        role=role,
        parts=[t.Part(text=text)],
    )


def message_text(message: t.Message) -> str:
    return "\n".join(p.text for p in message.parts if p.HasField("text"))


def build_card(
    name: str, description: str, url: str, skills: list[tuple[str, str, str]], version: str = "1.0.0"
) -> t.AgentCard:
    """skills are (id, name, description)"""
    return t.AgentCard(
        name=name,
        description=description,
        version=version,
        supported_interfaces=[
            t.AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version=PROTOCOL_VERSION_CURRENT)
        ],
        capabilities=t.AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[t.AgentSkill(id=i, name=n, description=d, tags=[i]) for i, n, d in skills],
    )


def _to_json(msg: ProtoMessage) -> dict[str, Any]:
    return MessageToDict(msg, preserving_proto_field_name=False)


def _parse(request: type[ProtoMessage], params: Any) -> Any:
    if not isinstance(params, dict):
        raise RpcError(INVALID_PARAMS, "params must be an object")
    try:
        return ParseDict(params, request(), ignore_unknown_fields=False)
    except Exception as exc:
        raise RpcError(INVALID_PARAMS, f"invalid params: {str(exc)[:200]}") from exc


class A2AServer:
    def __init__(self, card: t.AgentCard, handler: Handler, max_tasks: int = 500):
        self.card = card
        self.handler = handler
        self.max_tasks = max_tasks
        self._tasks: OrderedDict[str, t.Task] = OrderedDict()
        self._lock = threading.Lock()

    def card_json(self) -> dict[str, Any]:
        return _to_json(self.card)

    def _store(self, task: t.Task) -> None:
        with self._lock:
            self._tasks[task.id] = task
            self._tasks.move_to_end(task.id)
            while len(self._tasks) > self.max_tasks:
                self._tasks.popitem(last=False)

    def _set_state(
        self, task_id: str, state: int, message: t.Message | None = None, artifact_text: str | None = None
    ) -> t.Task:
        with self._lock:
            task = self._tasks[task_id]
            if task.status.state in TERMINAL_TASK_STATES:
                return task  # a canceled task stays canceled even if the worker finishes later
            task.status.CopyFrom(t.TaskStatus(state=state, message=message, timestamp=_now()))
            if artifact_text is not None:
                task.artifacts.append(
                    t.Artifact(artifact_id=uuid.uuid4().hex, name="answer", parts=[t.Part(text=artifact_text)])
                )
            return task

    def _run(self, task_id: str, text: str) -> None:
        self._set_state(task_id, t.TaskState.TASK_STATE_WORKING)
        try:
            answer = self.handler(text)
        except Exception as exc:
            # the caller only gets the type, details stay in our logs
            self._set_state(
                task_id,
                t.TaskState.TASK_STATE_FAILED,
                text_message(f"agent failed: {type(exc).__name__}", task_id=task_id),
            )
        else:
            self._set_state(task_id, t.TaskState.TASK_STATE_COMPLETED, text_message(answer, task_id=task_id), answer)

    def send_message(self, req: t.SendMessageRequest) -> dict[str, Any]:
        message = req.message
        text = message_text(message)
        if message.role != t.Role.ROLE_USER or not text.strip():
            raise RpcError(INVALID_PARAMS, "message needs the user role and a text part")
        task_id = uuid.uuid4().hex
        context_id = message.context_id or uuid.uuid4().hex
        task = t.Task(
            id=task_id,
            context_id=context_id,
            status=t.TaskStatus(state=t.TaskState.TASK_STATE_SUBMITTED, timestamp=_now()),
        )
        task.history.append(message)
        self._store(task)
        if req.configuration.return_immediately:
            threading.Thread(target=self._run, args=(task_id, text), daemon=True).start()
        else:
            self._run(task_id, text)
        return {"task": _to_json(self._get(task_id))}

    def _get(self, task_id: str) -> t.Task:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                raise RpcError(TASK_NOT_FOUND, "task not found")
            copy = t.Task()
            copy.CopyFrom(task)
            return copy

    def get_task(self, req: t.GetTaskRequest) -> dict[str, Any]:
        task = self._get(req.id)
        if req.HasField("history_length"):
            keep = req.history_length
            drop = len(task.history) - keep if keep else len(task.history)
            if drop > 0:
                del task.history[:drop]
        return _to_json(task)

    def cancel_task(self, req: t.CancelTaskRequest) -> dict[str, Any]:
        task = self._get(req.id)
        if task.status.state in TERMINAL_TASK_STATES:
            raise RpcError(TASK_NOT_CANCELABLE, "task is already finished")
        self._set_state(req.id, t.TaskState.TASK_STATE_CANCELED, text_message("canceled by the caller", task_id=req.id))
        return _to_json(self._get(req.id))

    def handle_rpc(self, body: Any) -> dict[str, Any]:
        """takes the decoded json body, always returns a json-rpc response object"""
        request_id = body.get("id") if isinstance(body, dict) else None
        try:
            if not isinstance(body, dict) or body.get("jsonrpc") != "2.0" or not isinstance(body.get("method"), str):
                raise RpcError(INVALID_REQUEST, "not a json-rpc 2.0 request")
            method, params = body["method"], body.get("params", {})
            if method == "SendMessage":
                result = self.send_message(_parse(t.SendMessageRequest, params))
            elif method == "GetTask":
                result = self.get_task(_parse(t.GetTaskRequest, params))
            elif method == "CancelTask":
                result = self.cancel_task(_parse(t.CancelTaskRequest, params))
            else:
                raise RpcError(METHOD_NOT_FOUND, f"method {method} is not supported")
        except RpcError as err:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": err.code, "message": err.message}}
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def handle_raw(self, raw: bytes) -> dict[str, Any]:
        try:
            body = json.loads(raw)
        except ValueError:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": PARSE_ERROR, "message": "invalid json"}}
        return self.handle_rpc(body)


@dataclass
class TaskResult:
    task_id: str
    context_id: str
    state: str
    text: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def done(self) -> bool:
        return self.state in {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"}

    @property
    def ok(self) -> bool:
        return self.state == "TASK_STATE_COMPLETED"


class A2AError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(f"a2a error {code}: {message}")
        self.code = code


class A2ATransportError(A2AError):
    """the remote answered with an http error status, so there is no json-rpc body to read"""


class A2AClient:
    def __init__(
        self, base_url: str, http: httpx.Client | None = None, api_key: str | None = None, timeout: float = 30.0
    ):
        self.base_url = base_url.rstrip("/")
        self.http = http or httpx.Client(timeout=timeout)
        self.headers = {VERSION_HEADER: PROTOCOL_VERSION_CURRENT, "content-type": "application/json"}
        if api_key:
            self.headers["x-api-key"] = api_key

    @staticmethod
    def _check(resp: Any) -> None:
        if resp.status_code >= 400:
            raise A2ATransportError(resp.status_code, f"http {resp.status_code}")

    def card(self) -> t.AgentCard:
        resp = self.http.get(self.base_url + AGENT_CARD_WELL_KNOWN_PATH, headers=self.headers)
        self._check(resp)
        # parsing with the sdk type rejects cards that are not valid a2a
        return ParseDict(resp.json(), t.AgentCard())

    def _call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        body = {"jsonrpc": "2.0", "id": uuid.uuid4().hex, "method": method, "params": params}
        resp = self.http.post(self.base_url + "/", json=body, headers=self.headers)
        self._check(resp)
        data = resp.json()
        if "error" in data:
            raise A2AError(data["error"]["code"], data["error"]["message"])
        result = data["result"]
        return result if isinstance(result, dict) else {}

    @staticmethod
    def _result(task: dict[str, Any]) -> TaskResult:
        status = task.get("status", {})
        message = status.get("message", {})
        text = "\n".join(p.get("text", "") for p in message.get("parts", []) if "text" in p)
        return TaskResult(task["id"], task.get("contextId", ""), status.get("state", ""), text, task)

    def send(self, text: str, context_id: str | None = None, wait: bool = True) -> TaskResult:
        msg = text_message(text, t.Role.ROLE_USER, context_id=context_id or "")
        params: dict[str, Any] = {"message": _to_json(msg)}
        if not wait:
            params["configuration"] = {"returnImmediately": True}
        return self._result(self._call("SendMessage", params)["task"])

    def get(self, task_id: str) -> TaskResult:
        return self._result(self._call("GetTask", {"id": task_id}))

    def cancel(self, task_id: str) -> TaskResult:
        return self._result(self._call("CancelTask", {"id": task_id}))


ROUTER_PROMPT = (
    "You route a user request to one of these agents.\n{agents}\n"
    'Reply with JSON only: {{"agent": "<exact agent name or none>"}}. Use none if no agent fits.'
)


@dataclass
class Delegation:
    answer: str
    agent: str | None
    task_state: str = ""


class Orchestrator:
    """reads the cards of its remote agents, picks one for each request, and passes the task along"""

    def __init__(self, llm: BaseChatModel, clients: list[A2AClient]):
        self.llm = llm
        self.clients = clients
        self._cards: dict[str, tuple[t.AgentCard, A2AClient]] = {}

    def discover(self) -> list[str]:
        self._cards.clear()
        for client in self.clients:
            try:
                card = client.card()
            except (httpx.HTTPError, A2AError, ValueError):
                continue  # one agent being down should not stop the rest from working
            self._cards[card.name] = (card, client)
        return sorted(self._cards)

    def _describe(self) -> str:
        lines = []
        for name, (card, _) in self._cards.items():
            skills = "; ".join(f"{s.name}: {s.description}" for s in card.skills)
            lines.append(f"- {name}: {card.description} Skills: {skills}")
        return "\n".join(lines)

    def pick(self, request: str) -> str | None:
        if not self._cards:
            self.discover()
        if not self._cards:
            return None
        reply = self.llm.invoke([("system", ROUTER_PROMPT.format(agents=self._describe())), ("human", request)])
        try:
            choice = extract_json(str(reply.content)).get("agent")
        except ValueError:
            return None
        # only names we actually discovered count, so the model cannot make us call something else
        return choice if choice in self._cards else None

    def handle(self, request: str) -> Delegation:
        agent = self.pick(request)
        if agent is None:
            return Delegation("I could not find an agent for that.", None)
        _, client = self._cards[agent]
        try:
            result = client.send(request)
        except (httpx.HTTPError, A2AError) as exc:
            return Delegation(f"{agent} could not be reached ({type(exc).__name__}).", agent, "TASK_STATE_FAILED")
        return Delegation(result.text, agent, result.state)


def llm_handler(llm: BaseChatModel, system: str) -> Handler:
    def handle(text: str) -> str:
        return str(llm.invoke([("system", system), ("human", text)]).content)

    return handle


def math_handler(llm: BaseChatModel) -> Handler:
    from agentforge.graph import build_react_graph
    from agentforge.tools.math_tools import calculator

    graph = build_react_graph(llm, [calculator], "You solve arithmetic. Always use the calculator tool.")

    def handle(text: str) -> str:
        result = graph.invoke({"messages": [("human", text)]}, config={"recursion_limit": 9})
        return str(result["messages"][-1].content)

    return handle

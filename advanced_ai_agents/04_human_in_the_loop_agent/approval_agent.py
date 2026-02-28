from dataclasses import dataclass, field
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command, interrupt

from agentforge.utils.ids import new_id

SYSTEM = (
    "You are a support agent with access to order tools. Look things up before acting. "
    "Refunds and account deletion need human approval, ask for them only when the customer clearly wants them."
)

SENSITIVE = {"issue_refund", "delete_account"}


@dataclass
class Backend:
    orders: dict[str, dict[str, Any]] = field(
        default_factory=lambda: {
            "A100": {"customer": "ada", "total": 59.0, "refunded": False},
            "B200": {"customer": "lee", "total": 240.0, "refunded": False},
        }
    )
    deleted: list[str] = field(default_factory=list)


def make_tools(backend: Backend) -> list[BaseTool]:
    @tool
    def lookup_order(order_id: str) -> str:
        """Look up an order by id."""
        order = backend.orders.get(order_id)
        return f"{order_id}: {order}" if order else "order not found"

    @tool
    def issue_refund(order_id: str, amount: float) -> str:
        """Refund an order. Needs human approval."""
        order = backend.orders.get(order_id)
        if not order:
            return "order not found"
        if order["refunded"]:
            return "already refunded"
        if amount > order["total"]:
            return f"cannot refund more than the order total {order['total']}"
        order["refunded"] = True
        return f"refunded {amount} for {order_id}"

    @tool
    def delete_account(customer: str) -> str:
        """Permanently delete a customer account. Needs human approval."""
        backend.deleted.append(customer)
        return f"account {customer} deleted"

    return [lookup_order, issue_refund, delete_account]


class ApprovalAgent:
    def __init__(self, llm: BaseChatModel, backend: Backend | None = None):
        self.backend = backend or Backend()
        self.tools = {t.name: t for t in make_tools(self.backend)}
        self.model = llm.bind_tools(list(self.tools.values()))
        self.graph = self._build()

    def agent(self, state: MessagesState) -> dict[str, Any]:
        return {"messages": [self.model.invoke([SystemMessage(content=SYSTEM), *state["messages"]])]}

    def run_tools(self, state: MessagesState) -> dict[str, Any]:
        calls = state["messages"][-1].tool_calls
        # ask every question first. interrupt() restarts this node on resume, so nothing with side effects may run before the last answer is in
        decisions: dict[str, dict[str, Any]] = {}
        for call in calls:
            if call["name"] in SENSITIVE:
                decisions[call["id"]] = interrupt({"tool": call["name"], "args": call["args"], "call_id": call["id"]})
        results = []
        for call in calls:
            decision = decisions.get(call["id"])
            if decision is not None and not decision.get("approve"):
                text = f"rejected by a human reviewer: {decision.get('reason') or 'no reason given'}"
            else:
                args = (decision or {}).get("edited_args") or call["args"]
                text = str(self.tools[call["name"]].invoke(args))
            results.append(ToolMessage(content=text, tool_call_id=call["id"], name=call["name"]))
        return {"messages": results}

    @staticmethod
    def route(state: MessagesState) -> str:
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else END

    def _build(self):
        g = StateGraph(MessagesState)
        g.add_node("agent", self.agent)
        g.add_node("tools", self.run_tools)
        g.add_edge(START, "agent")
        g.add_conditional_edges("agent", self.route, {"tools": "tools", END: END})
        g.add_edge("tools", "agent")
        return g.compile(checkpointer=InMemorySaver())

    # public api

    def _result(self, run_id: str, out: dict[str, Any]) -> dict[str, Any]:
        pending = out.get("__interrupt__")
        if pending:
            return {"run_id": run_id, "status": "awaiting_approval", "pending": [p.value for p in pending]}
        return {"run_id": run_id, "status": "done", "answer": str(out["messages"][-1].content)}

    def start(self, message: str) -> dict[str, Any]:
        run_id = new_id("run")
        out = self.graph.invoke({"messages": [HumanMessage(content=message)]}, self._config(run_id))
        return self._result(run_id, out)

    def decide(self, run_id: str, approve: bool, reason: str = "", edited_args: dict | None = None) -> dict[str, Any]:
        config = self._config(run_id)
        if not self.graph.get_state(config).next:
            raise KeyError(run_id)
        decision = {"approve": approve, "reason": reason, "edited_args": edited_args}
        return self._result(run_id, self.graph.invoke(Command(resume=decision), config))

    @staticmethod
    def _config(run_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": run_id}, "recursion_limit": 15}

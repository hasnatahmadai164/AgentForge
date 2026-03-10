import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, TypedDict

from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from agentforge.guardrails import Guard
from agentforge.rag.retrievers import BM25Retriever
from agentforge.utils.ids import new_id

KB_PATH = Path(__file__).with_name("support_kb.md")
ORDER_ID = re.compile(r"\b[A-Z]\d{3}\b")

TRIAGE = """[triage] Classify the customer message.
Reply as json: {{"intent": "billing|technical|account|legal|other", "sentiment": "positive|neutral|negative", "urgency": "low|medium|high"}}

Message: {message}"""

ANSWER = """[answer] You are a friendly support agent. Answer using only the knowledge base and order facts below.
Cite knowledge base articles in brackets like [1]. If they do not cover the question, say you will pass it to a human.

Knowledge base:
{kb}

Order facts:
{orders}

Customer: {message}"""

HANDOFF = """[handoff] Write a two sentence internal summary of this customer issue for the human agent who will take over.

Customer message: {message}
Intent: {intent}, sentiment: {sentiment}, urgency: {urgency}"""


class Triage(BaseModel):
    intent: Literal["billing", "technical", "account", "legal", "other"]
    sentiment: Literal["positive", "neutral", "negative"] = "neutral"
    urgency: Literal["low", "medium", "high"] = "low"


@dataclass
class Ticket:
    id: str
    summary: str
    priority: str
    intent: str


@dataclass
class TicketStore:
    tickets: list[Ticket] = field(default_factory=list)

    def create(self, summary: str, priority: str, intent: str) -> Ticket:
        ticket = Ticket(new_id("TCK"), summary, priority, intent)
        self.tickets.append(ticket)
        return ticket


def load_kb(path: Path = KB_PATH) -> list[Document]:
    docs = []
    for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]:
        title, _, body = block.partition("\n")
        docs.append(Document(page_content=f"{title}\n{body.strip()}", metadata={"source": title.strip()}))
    return docs


class State(TypedDict, total=False):
    message: str
    triage: Triage
    kb: list[Document]
    orders: str
    reason: str
    route: str
    result: dict[str, Any]


class SupportAgent:
    def __init__(
        self,
        llm: BaseChatModel,
        kb: list[Document],
        orders: dict[str, dict[str, Any]] | None = None,
        tickets: TicketStore | None = None,
    ):
        self.llm = llm
        self.retriever = BM25Retriever(docs=kb, k=2)
        self.orders = orders or {}
        self.tickets = tickets or TicketStore()
        self.guard = Guard()
        self.graph = self._build()

    def triage(self, state: State) -> State:
        return {"triage": self.llm.with_structured_output(Triage).invoke(TRIAGE.format(message=state["message"]))}

    def retrieve(self, state: State) -> State:
        facts = []
        for oid in ORDER_ID.findall(state["message"]):
            order = self.orders.get(oid)
            facts.append(f"{oid}: {order}" if order else f"{oid}: no such order")
        return {"kb": self.retriever.invoke(state["message"]), "orders": "\n".join(facts) or "none"}

    def decide(self, state: State) -> State:
        t = state["triage"]
        reasons = []
        if t.intent == "legal":
            reasons.append("legal topics always go to a human")
        if t.sentiment == "negative" and t.urgency == "high":
            reasons.append("angry customer with an urgent problem")
        if not state["kb"] and state["orders"] == "none":
            reasons.append("nothing in the knowledge base matches")
        return {"route": "escalate" if reasons else "answer", "reason": "; ".join(reasons)}

    @staticmethod
    def pick(state: State) -> str:
        return state["route"]

    def answer(self, state: State) -> State:
        kb = "\n\n".join(f"[{i}] {d.page_content}" for i, d in enumerate(state["kb"], 1))
        text = str(
            self.llm.invoke(ANSWER.format(kb=kb, orders=state["orders"], message=state["message"])).content
        ).strip()
        return {"result": {"action": "answered", "reply": text, "sources": [d.metadata["source"] for d in state["kb"]]}}

    def escalate(self, state: State) -> State:
        t = state["triage"]
        summary = str(
            self.llm.invoke(
                HANDOFF.format(message=state["message"], intent=t.intent, sentiment=t.sentiment, urgency=t.urgency)
            ).content
        ).strip()
        ticket = self.tickets.create(summary, priority="high" if t.urgency == "high" else "normal", intent=t.intent)
        reply = f"I have passed this to a human colleague. Your ticket number is {ticket.id}."
        return {
            "result": {"action": "escalated", "reply": reply, "ticket_id": ticket.id, "reason": state.get("reason", "")}
        }

    def _build(self):
        g = StateGraph(State)
        g.add_node("triage", self.triage)
        g.add_node("retrieve", self.retrieve)
        g.add_node("decide", self.decide)
        g.add_node("answer", self.answer)
        g.add_node("escalate", self.escalate)
        g.add_edge(START, "triage")
        g.add_edge("triage", "retrieve")
        g.add_edge("retrieve", "decide")
        g.add_conditional_edges("decide", self.pick, {"answer": "answer", "escalate": "escalate"})
        g.add_edge("answer", END)
        g.add_edge("escalate", END)
        return g.compile()

    def handle(self, message: str) -> dict[str, Any]:
        checked = self.guard.check_input(message)
        if not checked.allowed:
            return {"action": "refused", "reply": "Sorry, I can not process that message.", "reasons": checked.reasons}
        out = self.graph.invoke({"message": checked.text})
        return {**out["result"], "triage": out["triage"].model_dump()}

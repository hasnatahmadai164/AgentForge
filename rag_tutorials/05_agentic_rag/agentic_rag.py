import operator
from typing import Annotated, Any, TypedDict

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from agentforge.rag.answer import NO_CONTEXT, generate_answer
from agentforge.rag.citations import format_context
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store

ROUTE = """[route] Decide if the question needs the company knowledge base.
Greetings, chit chat and general knowledge do not. Reply with one word: RETRIEVE or DIRECT.

Question: {question}"""

GRADE = """[grade] Do these passages contain information that helps answer the question?
Reply with one word: yes or no.

Question: {question}

Passages:
{context}"""

REWRITE = """[rewrite] The search below returned nothing useful. Write a better search query for the same need.
Reply with the query only.

Question: {question}
Previous query: {query}"""


class State(TypedDict, total=False):
    question: str
    query: str
    route: str
    docs: list[Document]
    relevant: bool
    attempts: int
    answer: str
    sources: list[dict[str, Any]]
    trace: Annotated[list[str], operator.add]


class AgenticRAG:
    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, max_rewrites: int = 2, k: int = 4):
        self.llm = llm
        self.max_rewrites = max_rewrites
        self.k = k
        self.store = build_vector_store([], embeddings)
        self.graph = self._build()

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 500, 60)
        self.store.add_documents(chunks)
        return len(chunks)

    def _ask_llm(self, prompt: str) -> str:
        return str(self.llm.invoke(prompt).content).strip()

    # graph nodes
    def route(self, state: State) -> State:
        choice = self._ask_llm(ROUTE.format(question=state["question"])).upper()
        route = "direct" if choice.startswith("DIRECT") else "retrieve"
        return {"route": route, "query": state["question"], "attempts": 0, "trace": [f"route:{route}"]}

    def direct(self, state: State) -> State:
        return {"answer": self._ask_llm(state["question"]), "sources": [], "trace": ["direct_answer"]}

    def retrieve(self, state: State) -> State:
        docs = self.store.similarity_search(state["query"], k=self.k)
        return {"docs": docs, "trace": [f"retrieve:{state['query']}"]}

    def grade(self, state: State) -> State:
        docs = state.get("docs", [])
        if not docs:
            return {"relevant": False, "trace": ["grade:empty"]}
        verdict = self._ask_llm(GRADE.format(question=state["question"], context=format_context(docs)))
        ok = verdict.lower().startswith("y")
        return {"relevant": ok, "trace": [f"grade:{'yes' if ok else 'no'}"]}

    def rewrite(self, state: State) -> State:
        query = self._ask_llm(REWRITE.format(question=state["question"], query=state["query"]))
        return {"query": query or state["query"], "attempts": state["attempts"] + 1, "trace": [f"rewrite:{query}"]}

    def generate(self, state: State) -> State:
        out = generate_answer(self.llm, state["question"], state["docs"])
        return {"answer": out.text, "sources": [vars(s) for s in out.sources], "trace": ["generate"]}

    def give_up(self, state: State) -> State:
        return {"answer": NO_CONTEXT, "sources": [], "trace": ["give_up"]}

    # edges
    def after_route(self, state: State) -> str:
        return state["route"]

    def after_grade(self, state: State) -> str:
        if state["relevant"]:
            return "generate"
        return "rewrite" if state["attempts"] < self.max_rewrites else "give_up"

    def _build(self):
        g = StateGraph(State)
        for name in ("route", "direct", "retrieve", "grade", "rewrite", "generate", "give_up"):
            g.add_node(name, getattr(self, name))
        g.add_edge(START, "route")
        g.add_conditional_edges("route", self.after_route, {"direct": "direct", "retrieve": "retrieve"})
        g.add_edge("retrieve", "grade")
        g.add_conditional_edges(
            "grade", self.after_grade, {"generate": "generate", "rewrite": "rewrite", "give_up": "give_up"}
        )
        g.add_edge("rewrite", "retrieve")
        for end in ("direct", "generate", "give_up"):
            g.add_edge(end, END)
        return g.compile()

    def ask(self, question: str) -> dict[str, Any]:
        out = self.graph.invoke({"question": question})
        return {"answer": out["answer"], "sources": out.get("sources", []), "trace": out["trace"]}

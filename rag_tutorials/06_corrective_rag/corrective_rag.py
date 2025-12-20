import operator
from collections.abc import Callable
from typing import Annotated, Any, TypedDict

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from agentforge.rag.answer import NO_CONTEXT, generate_answer
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store
from agentforge.utils.json_utils import extract_json

GRADE = """[grade] Judge each passage for whether it helps answer the question.
Reply with json only: {{"grades": ["yes", "no", ...]}} with one entry per passage, same order.

Question: {question}

Passages:
{passages}"""

REWRITE = """[rewrite] Turn the question into a short web search query. Reply with the query only.

Question: {question}"""

SearchFn = Callable[[str], list[Document]]


class State(TypedDict, total=False):
    question: str
    docs: list[Document]
    kept: list[Document]
    used_fallback: bool
    answer: str
    sources: list[dict[str, Any]]
    trace: Annotated[list[str], operator.add]


def no_search(_: str) -> list[Document]:
    return []


class CorrectiveRAG:
    """corrective RAG: grade what was retrieved, throw away the junk, search elsewhere if too little is left"""

    def __init__(
        self, llm: BaseChatModel, embeddings: Embeddings, fallback_search: SearchFn = no_search, min_relevant: int = 1
    ):
        self.llm = llm
        self.fallback_search = fallback_search
        self.min_relevant = min_relevant
        self.store = build_vector_store([], embeddings)
        self.graph = self._build()

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 450, 50)
        self.store.add_documents(chunks)
        return len(chunks)

    def grade_documents(self, question: str, docs: list[Document]) -> list[bool]:
        if not docs:
            return []
        passages = "\n".join(f"[{i}] {d.page_content[:400]}" for i, d in enumerate(docs))
        raw = str(self.llm.invoke(GRADE.format(question=question, passages=passages)).content)
        try:
            grades = extract_json(raw)["grades"]
            if len(grades) != len(docs):
                raise ValueError("wrong number of grades")
            return [str(g).strip().lower().startswith("y") for g in grades]
        except (ValueError, KeyError, TypeError):
            # a broken grader should not wipe out good context, keep everything
            return [True] * len(docs)

    def retrieve(self, state: State) -> State:
        return {"docs": self.store.similarity_search(state["question"], k=5), "trace": ["retrieve"]}

    def grade(self, state: State) -> State:
        flags = self.grade_documents(state["question"], state["docs"])
        kept = [d for d, ok in zip(state["docs"], flags, strict=True) if ok]
        return {"kept": kept, "trace": [f"grade:{len(kept)}/{len(flags)}"]}

    def fallback(self, state: State) -> State:
        query = str(self.llm.invoke(REWRITE.format(question=state["question"])).content).strip()
        extra = self.fallback_search(query)
        return {"kept": state.get("kept", []) + extra, "used_fallback": True, "trace": [f"fallback:{len(extra)}"]}

    def generate(self, state: State) -> State:
        if not state.get("kept"):
            return {"answer": NO_CONTEXT, "sources": [], "trace": ["generate:empty"]}
        out = generate_answer(self.llm, state["question"], state["kept"])
        return {"answer": out.text, "sources": [vars(s) for s in out.sources], "trace": ["generate"]}

    def need_fallback(self, state: State) -> str:
        return "fallback" if len(state["kept"]) < self.min_relevant else "generate"

    def _build(self):
        g = StateGraph(State)
        g.add_node("retrieve", self.retrieve)
        g.add_node("grade", self.grade)
        g.add_node("fallback", self.fallback)
        g.add_node("generate", self.generate)
        g.add_edge(START, "retrieve")
        g.add_edge("retrieve", "grade")
        g.add_conditional_edges("grade", self.need_fallback, {"fallback": "fallback", "generate": "generate"})
        g.add_edge("fallback", "generate")
        g.add_edge("generate", END)
        return g.compile()

    def ask(self, question: str) -> dict[str, Any]:
        out = self.graph.invoke({"question": question})
        return {
            "answer": out["answer"],
            "sources": out["sources"],
            "used_fallback": out.get("used_fallback", False),
            "trace": out["trace"],
        }

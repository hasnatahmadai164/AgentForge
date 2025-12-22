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

GROUNDED = """[grounded] Is every claim in the answer supported by the context? Reply yes or no.

Context:
{context}

Answer: {answer}"""

USEFUL = """[useful] Does the answer actually address the question? Reply yes or no.

Question: {question}
Answer: {answer}"""

REWRITE = """[rewrite] The answer did not address the question. Write a better search query. Reply with the query only.

Question: {question}"""


class State(TypedDict, total=False):
    question: str
    query: str
    docs: list[Document]
    answer: str
    sources: list[dict[str, Any]]
    grounded: bool
    useful: bool
    regenerations: int
    rewrites: int
    reflections: Annotated[list[str], operator.add]


class SelfRAG:
    """answer, then critique the answer. regenerate if it is not grounded, re-search if it is off topic"""

    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, max_regenerations: int = 1, max_rewrites: int = 1):
        self.llm = llm
        self.max_regenerations = max_regenerations
        self.max_rewrites = max_rewrites
        self.store = build_vector_store([], embeddings)
        self.graph = self._build()

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 450, 50)
        self.store.add_documents(chunks)
        return len(chunks)

    def _yes(self, prompt: str) -> bool:
        return str(self.llm.invoke(prompt).content).strip().lower().startswith("y")

    def retrieve(self, state: State) -> State:
        query = state.get("query") or state["question"]
        return {"query": query, "docs": self.store.similarity_search(query, k=4)}

    def generate(self, state: State) -> State:
        out = generate_answer(self.llm, state["question"], state["docs"])
        return {"answer": out.text, "sources": [vars(s) for s in out.sources]}

    def check_grounded(self, state: State) -> State:
        if state["answer"] == NO_CONTEXT:
            return {"grounded": True, "reflections": ["grounded:skipped"]}
        ok = self._yes(GROUNDED.format(context=format_context(state["docs"]), answer=state["answer"]))
        return {"grounded": ok, "reflections": [f"grounded:{ok}"]}

    def bump_regen(self, state: State) -> State:
        return {"regenerations": state.get("regenerations", 0) + 1}

    def check_useful(self, state: State) -> State:
        ok = self._yes(USEFUL.format(question=state["question"], answer=state["answer"]))
        return {"useful": ok, "reflections": [f"useful:{ok}"]}

    def rewrite(self, state: State) -> State:
        query = str(self.llm.invoke(REWRITE.format(question=state["question"])).content).strip()
        return {
            "query": query or state["question"],
            "rewrites": state.get("rewrites", 0) + 1,
            "reflections": [f"rewrite:{query}"],
        }

    def after_grounded(self, state: State) -> str:
        if state["grounded"]:
            return "useful"
        return "regen" if state.get("regenerations", 0) < self.max_regenerations else "useful"

    def after_useful(self, state: State) -> str:
        if state["useful"] or state.get("rewrites", 0) >= self.max_rewrites:
            return "done"
        return "rewrite"

    def _build(self):
        g = StateGraph(State)
        g.add_node("retrieve", self.retrieve)
        g.add_node("generate", self.generate)
        g.add_node("check_grounded", self.check_grounded)
        g.add_node("bump_regen", self.bump_regen)
        g.add_node("check_useful", self.check_useful)
        g.add_node("rewrite", self.rewrite)
        g.add_edge(START, "retrieve")
        g.add_edge("retrieve", "generate")
        g.add_edge("generate", "check_grounded")
        g.add_conditional_edges(
            "check_grounded", self.after_grounded, {"regen": "bump_regen", "useful": "check_useful"}
        )
        g.add_edge("bump_regen", "generate")
        g.add_conditional_edges("check_useful", self.after_useful, {"done": END, "rewrite": "rewrite"})
        g.add_edge("rewrite", "retrieve")
        return g.compile()

    def ask(self, question: str) -> dict[str, Any]:
        out = self.graph.invoke({"question": question})
        return {"answer": out["answer"], "sources": out["sources"], "reflections": out["reflections"]}

import operator
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict

from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel, Field

from agentforge.rag.retrievers import BM25Retriever
from agentforge.rag.splitters import split_documents

Searcher = Callable[[str], list[Document]]

PLAN = """[plan] Split the research question into {n} independent sub questions that can be searched separately.
Reply as json: {{"questions": ["...", "..."]}}

Question: {question}"""

SUMMARIZE = """[summarize] Using only the sources, answer the sub question in 2 to 4 sentences.
If the sources do not contain the answer, say "no evidence found".

Sub question: {sub}

Sources:
{sources}"""

REVIEW = """[review] Given the notes, is anything important about the main question still missing?
Reply as json: {{"missing": ["follow up question", ...]}} with an empty list when the notes are enough.

Main question: {question}

Notes:
{notes}"""

WRITE = """[write] Write a research report that answers the question. Use only the notes, cite them like [1], [2],
and mention anything the notes could not answer. Use short sections.

Question: {question}

Numbered notes:
{notes}"""


class SubQuestions(BaseModel):
    questions: list[str] = Field(min_length=1, max_length=6)


class Gaps(BaseModel):
    missing: list[str] = Field(default_factory=list)


@dataclass
class Note:
    question: str
    summary: str
    sources: list[str]


class State(TypedDict, total=False):
    question: str
    pending: list[str]
    notes: Annotated[list[Note], operator.add]
    rounds: int
    report: str


class CorpusSearcher:
    """local stand in for a web search tool, bm25 over a folder of documents"""

    def __init__(self, docs: list[Document], k: int = 3):
        self.retriever = BM25Retriever(docs=split_documents(docs, 600, 60), k=k)

    def __call__(self, query: str) -> list[Document]:
        return self.retriever.invoke(query)


class DeepResearcher:
    def __init__(self, llm: BaseChatModel, searcher: Searcher, breadth: int = 3, max_rounds: int = 2):
        self.llm = llm
        self.searcher = searcher
        self.breadth = breadth
        self.max_rounds = max_rounds
        self.graph = self._build()

    def plan(self, state: State) -> State:
        out = self.llm.with_structured_output(SubQuestions).invoke(
            PLAN.format(n=self.breadth, question=state["question"])
        )
        return {"pending": out.questions[: self.breadth], "rounds": 1}

    def fan_out(self, state: State) -> list[Send]:
        # one parallel branch per sub question
        return [Send("research", {"sub": q, "question": state["question"]}) for q in state["pending"]]

    def research(self, task: dict[str, str]) -> State:
        docs = self.searcher(task["sub"])
        sources = (
            "\n".join(f"- ({d.metadata.get('source', '?')}) {d.page_content[:500]}" for d in docs) or "(nothing found)"
        )
        summary = str(self.llm.invoke(SUMMARIZE.format(sub=task["sub"], sources=sources)).content).strip()
        return {"notes": [Note(task["sub"], summary, sorted({str(d.metadata.get("source", "?")) for d in docs}))]}

    def review(self, state: State) -> State:
        if state["rounds"] >= self.max_rounds:
            return {"pending": []}
        notes = "\n".join(f"- {n.question}: {n.summary}" for n in state["notes"])
        gaps = self.llm.with_structured_output(Gaps).invoke(REVIEW.format(question=state["question"], notes=notes))
        asked = {n.question for n in state["notes"]}
        fresh = [q for q in gaps.missing if q not in asked][: self.breadth]
        return {"pending": fresh, "rounds": state["rounds"] + (1 if fresh else 0)}

    def more_research(self, state: State) -> str | list[Send]:
        return self.fan_out(state) if state["pending"] else "write"

    def write(self, state: State) -> State:
        numbered = "\n".join(
            f"[{i}] {n.question}: {n.summary} (sources: {', '.join(n.sources) or 'none'})"
            for i, n in enumerate(state["notes"], 1)
        )
        return {
            "report": str(self.llm.invoke(WRITE.format(question=state["question"], notes=numbered)).content).strip()
        }

    def _build(self):
        g = StateGraph(State)
        g.add_node("plan", self.plan)
        g.add_node("research", self.research)
        g.add_node("review", self.review)
        g.add_node("write", self.write)
        g.add_edge(START, "plan")
        g.add_conditional_edges("plan", self.fan_out, ["research"])
        g.add_edge("research", "review")
        g.add_conditional_edges("review", self.more_research, ["research", "write"])
        g.add_edge("write", END)
        return g.compile()

    def run(self, question: str) -> dict[str, Any]:
        out = self.graph.invoke({"question": question, "notes": []})
        return {
            "report": out["report"],
            "rounds": out["rounds"],
            "notes": [{"question": n.question, "summary": n.summary, "sources": n.sources} for n in out["notes"]],
        }

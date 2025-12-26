from functools import lru_cache

from fastapi import APIRouter, Depends
from graph_rag import GraphRAG
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/graphrag", tags=["graph-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2)


@lru_cache
def get_rag() -> GraphRAG:
    return GraphRAG(get_llm())


@router.post("/ingest")
def ingest(texts: list[str], rag: GraphRAG = Depends(get_rag)) -> dict[str, int]:
    return {"relations_added": rag.ingest(documents_from_texts(texts)), "entities": rag.graph.number_of_nodes()}


@router.post("/ask")
def ask(body: AskRequest, rag: GraphRAG = Depends(get_rag)) -> dict:
    answer, facts = rag.ask(body.question)
    return {"answer": answer.text, "facts": [f.line() for f in facts]}


@router.get("/entities")
def entities(rag: GraphRAG = Depends(get_rag)) -> list[str]:
    return sorted(rag.graph.nodes)


app = create_app("Graph RAG", [router])

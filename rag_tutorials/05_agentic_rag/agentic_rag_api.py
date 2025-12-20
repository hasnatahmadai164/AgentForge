from functools import lru_cache

from agentic_rag import AgenticRAG
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/agentic", tags=["agentic-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


@lru_cache
def get_rag() -> AgenticRAG:
    return AgenticRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(texts: list[str], rag: AgenticRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(texts))}


@router.post("/ask")
def ask(body: AskRequest, rag: AgenticRAG = Depends(get_rag)) -> dict:
    return rag.ask(body.question)


app = create_app("Agentic RAG", [router])

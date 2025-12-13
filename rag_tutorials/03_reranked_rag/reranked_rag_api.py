from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from reranked_rag import RerankedRAG, Reranker

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/rerank", tags=["reranked-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3)
    reranker: Reranker = "lexical"


@lru_cache
def get_rag() -> RerankedRAG:
    return RerankedRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(texts: list[str], rag: RerankedRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(texts))}


@router.post("/ask")
def ask(body: AskRequest, rag: RerankedRAG = Depends(get_rag)) -> dict:
    out = rag.ask(body.question, body.reranker)
    return {"answer": out.text, "sources": [vars(s) for s in out.sources]}


app = create_app("Reranked RAG", [router])

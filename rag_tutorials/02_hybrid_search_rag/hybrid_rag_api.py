from functools import lru_cache

from fastapi import APIRouter, Depends
from hybrid_rag import HybridRAG, Mode
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/hybrid", tags=["hybrid-rag"])


class IngestRequest(BaseModel):
    texts: list[str] = Field(min_length=1)


class AskRequest(BaseModel):
    question: str = Field(min_length=3)
    k: int = Field(default=4, ge=1, le=20)
    mode: Mode = "hybrid"


@lru_cache
def get_rag() -> HybridRAG:
    return HybridRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(body: IngestRequest, rag: HybridRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(body.texts))}


@router.post("/ask")
def ask(body: AskRequest, rag: HybridRAG = Depends(get_rag)) -> dict:
    out = rag.ask(body.question, body.k, body.mode)
    return {"answer": out.text, "sources": [vars(s) for s in out.sources], "mode": body.mode}


@router.get("/trace")
def trace(question: str, k: int = 4, rag: HybridRAG = Depends(get_rag)) -> dict[str, list[str]]:
    return rag.trace(question, k)


app = create_app("Hybrid Search RAG", [router])

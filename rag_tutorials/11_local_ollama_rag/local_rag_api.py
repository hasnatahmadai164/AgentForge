from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from local_rag import LocalRAG, check_ollama, local_settings
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.llm.factory import get_chat_model, get_embeddings
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/local", tags=["local-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2)
    k: int = Field(default=4, ge=1, le=10)


@lru_cache
def get_rag() -> LocalRAG:
    s = local_settings()
    status = check_ollama(s)
    if not status.ready:
        raise HTTPException(503, detail=f"ollama not ready, missing: {status.missing or 'server unreachable'}")
    return LocalRAG(get_chat_model(s), get_embeddings(s), s.data_dir / "local_rag.jsonl")


@router.get("/health")
def health() -> dict:
    status = check_ollama(local_settings())
    return {
        "ready": status.ready,
        "reachable": status.reachable,
        "missing_models": status.missing,
        "available": status.available,
    }


@router.post("/ingest")
def ingest(texts: list[str], rag: LocalRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(texts))}


@router.post("/ask")
def ask(body: AskRequest, rag: LocalRAG = Depends(get_rag)) -> dict:
    out = rag.ask(body.question, body.k)
    return {"answer": out.text, "sources": [vars(s) for s in out.sources]}


app = create_app("Local Ollama RAG", [router])

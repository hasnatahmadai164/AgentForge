from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from self_rag import SelfRAG

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/selfrag", tags=["self-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2)


@lru_cache
def get_rag() -> SelfRAG:
    return SelfRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(texts: list[str], rag: SelfRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(texts))}


@router.post("/ask")
def ask(body: AskRequest, rag: SelfRAG = Depends(get_rag)) -> dict:
    return rag.ask(body.question)


app = create_app("Self RAG", [router])

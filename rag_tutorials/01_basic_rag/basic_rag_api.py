from functools import lru_cache

from basic_rag import BasicRAG
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm

router = APIRouter(prefix="/rag", tags=["basic-rag"])


class IngestRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=200)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    k: int = Field(default=4, ge=1, le=20)


class SourceOut(BaseModel):
    id: int
    source: str
    page: int | None = None
    snippet: str


class AnswerOut(BaseModel):
    answer: str
    sources: list[SourceOut]


@lru_cache
def get_rag() -> BasicRAG:
    return BasicRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(body: IngestRequest, rag: BasicRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest_texts(body.texts), "total_chunks": rag.chunk_count}


@router.post("/ask", response_model=AnswerOut)
def ask(body: AskRequest, rag: BasicRAG = Depends(get_rag)) -> AnswerOut:
    result = rag.ask(body.question, body.k)
    return AnswerOut(answer=result.text, sources=[SourceOut(**vars(s)) for s in result.sources])


app = create_app("Basic RAG", [router])

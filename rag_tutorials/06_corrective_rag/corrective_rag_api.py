from functools import lru_cache

from corrective_rag import CorrectiveRAG
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/crag", tags=["corrective-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2)


@lru_cache
def get_rag() -> CorrectiveRAG:
    # plug a real search tool in here, e.g. a tavily or serpapi wrapper that returns Documents
    return CorrectiveRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(texts: list[str], rag: CorrectiveRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(texts))}


@router.post("/ask")
def ask(body: AskRequest, rag: CorrectiveRAG = Depends(get_rag)) -> dict:
    return rag.ask(body.question)


app = create_app("Corrective RAG", [router])

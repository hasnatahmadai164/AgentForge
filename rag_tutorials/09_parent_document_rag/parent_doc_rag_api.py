from functools import lru_cache

from fastapi import APIRouter, Depends
from parent_doc_rag import ParentDocumentRAG
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/parent", tags=["parent-document-rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2)
    k: int = Field(default=3, ge=1, le=10)


@lru_cache
def get_rag() -> ParentDocumentRAG:
    return ParentDocumentRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(texts: list[str], rag: ParentDocumentRAG = Depends(get_rag)) -> dict[str, int]:
    parents, children = rag.ingest(documents_from_texts(texts))
    return {"parents": parents, "children": children}


@router.post("/ask")
def ask(body: AskRequest, rag: ParentDocumentRAG = Depends(get_rag)) -> dict:
    out = rag.ask(body.question, body.k)
    return {"answer": out.text, "sources": [vars(s) for s in out.sources]}


app = create_app("Parent Document RAG", [router])

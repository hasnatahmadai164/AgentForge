from functools import lru_cache

from conversational_rag import ConversationalRAG
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm
from agentforge.rag.loaders import documents_from_texts

router = APIRouter(prefix="/convo", tags=["conversational-rag"])


class Turn(BaseModel):
    question: str = Field(min_length=2)
    k: int = Field(default=4, ge=1, le=10)


@lru_cache
def get_rag() -> ConversationalRAG:
    return ConversationalRAG(get_llm(), get_embedder())


@router.post("/ingest")
def ingest(texts: list[str], rag: ConversationalRAG = Depends(get_rag)) -> dict[str, int]:
    return {"chunks_added": rag.ingest(documents_from_texts(texts))}


@router.post("/{session_id}/ask")
def ask(session_id: str, body: Turn, rag: ConversationalRAG = Depends(get_rag)) -> dict:
    answer, standalone = rag.ask(session_id, body.question, body.k)
    return {"answer": answer.text, "standalone_question": standalone, "sources": [vars(s) for s in answer.sources]}


@router.delete("/{session_id}", status_code=204)
def forget(session_id: str, rag: ConversationalRAG = Depends(get_rag)) -> None:
    rag.forget(session_id)


app = create_app("Conversational RAG", [router])

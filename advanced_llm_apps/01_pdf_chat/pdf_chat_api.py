from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pdf_chat import PdfChat, PdfError
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm

router = APIRouter(prefix="/pdf", tags=["pdf-chat"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    doc_id: str | None = None
    k: int = Field(default=4, ge=1, le=10)


@lru_cache
def get_chat() -> PdfChat:
    return PdfChat(get_llm(), get_embedder())


@router.post("/upload")
async def upload(file: UploadFile, chat: PdfChat = Depends(get_chat)) -> dict[str, object]:
    data = await file.read()
    try:
        rec = chat.add_pdf(file.filename or "upload.pdf", data)
    except PdfError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"doc_id": rec.doc_id, "name": rec.name, "pages": rec.pages, "chunks": rec.chunks}


@router.get("/files")
def files(chat: PdfChat = Depends(get_chat)) -> list[dict[str, object]]:
    return [vars(r) for r in chat.files.values()]


@router.post("/ask")
def ask(body: AskRequest, chat: PdfChat = Depends(get_chat)) -> dict[str, object]:
    try:
        out = chat.ask(body.question, body.doc_id, body.k)
    except PdfError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"answer": out.text, "sources": [vars(s) for s in out.sources]}


@router.delete("/files/{doc_id}", status_code=204)
def delete(doc_id: str, chat: PdfChat = Depends(get_chat)) -> None:
    try:
        chat.remove(doc_id)
    except PdfError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


app = create_app("PDF Chat", [router])

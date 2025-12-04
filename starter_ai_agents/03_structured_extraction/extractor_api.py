from functools import lru_cache

from extractor import Extractor, Invoice
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/extract", tags=["extraction"])


class ExtractRequest(BaseModel):
    text: str = Field(min_length=10, max_length=20000)


class ExtractResponse(BaseModel):
    invoice: Invoice | None
    attempts: int
    issues: list[str]


@lru_cache
def get_extractor() -> Extractor:
    return Extractor(get_llm())


@router.post("/invoice", response_model=ExtractResponse)
def extract_invoice(body: ExtractRequest, extractor: Extractor = Depends(get_extractor)) -> ExtractResponse:
    result = extractor.extract(body.text)
    return ExtractResponse(invoice=result.invoice, attempts=result.attempts, issues=result.issues)


app = create_app("Structured Extraction", [router])

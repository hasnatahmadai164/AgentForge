from functools import lru_cache

from doc_pipeline import SCHEMAS, DocPipeline
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/docs", tags=["doc-pipeline"])


class DocIn(BaseModel):
    text: str = Field(min_length=1, max_length=50000)


@lru_cache
def get_pipeline() -> DocPipeline:
    return DocPipeline(get_llm())


@router.post("/process")
def process(body: DocIn, p: DocPipeline = Depends(get_pipeline)) -> dict[str, object]:
    return vars(p.process(body.text))


@router.post("/classify")
def classify(body: DocIn, p: DocPipeline = Depends(get_pipeline)) -> dict[str, object]:
    kind, conf = p.classify(body.text)
    return {"type": kind, "confidence": conf}


@router.get("/schemas")
def schemas() -> dict[str, object]:
    return {name: model.model_json_schema() for name, model in SCHEMAS.items()}


app = create_app("Document Pipeline", [router])

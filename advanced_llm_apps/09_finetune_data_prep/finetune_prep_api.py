from fastapi import APIRouter
from finetune_prep import check_example, prepare
from pydantic import BaseModel, Field

from agentforge.api import create_app

router = APIRouter(prefix="/finetune", tags=["finetune-prep"])


class Message(BaseModel):
    role: str
    content: str


class Example(BaseModel):
    messages: list[Message]


class PrepIn(BaseModel):
    examples: list[Example] = Field(min_length=1, max_length=5000)
    max_tokens: int = Field(default=4096, ge=64, le=65536)
    validation_fraction: float = Field(default=0.1, ge=0, le=0.5)
    scrub_pii: bool = True


@router.post("/validate")
def validate(body: PrepIn) -> dict[str, object]:
    rows = [e.model_dump() for e in body.examples]
    problems = {i: p for i, row in enumerate(rows) if (p := check_example(row))}
    return {"valid": len(rows) - len(problems), "invalid": problems}


@router.post("/prepare")
def prep(body: PrepIn) -> dict[str, object]:
    train, val, report = prepare(
        [e.model_dump() for e in body.examples], body.max_tokens, body.validation_fraction, body.scrub_pii
    )
    return {"train": train, "validation": val, "report": report.as_dict()}


app = create_app("Fine Tune Data Prep", [router])

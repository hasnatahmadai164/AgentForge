"""Turn messy documents into validated structured data. Classify, extract with a
type specific schema, check business rules, and ask the model to repair mistakes."""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, ValidationError

from agentforge.utils.json_utils import extract_json

DocType = Literal["invoice", "resume", "support_email", "unknown"]


class LineItem(BaseModel):
    description: str
    quantity: float = Field(gt=0)
    unit_price: float = Field(ge=0)


class Invoice(BaseModel):
    vendor: str
    invoice_number: str
    issue_date: date
    currency: str = Field(min_length=3, max_length=3)
    items: list[LineItem] = Field(min_length=1)
    total: float = Field(ge=0)


class Resume(BaseModel):
    name: str
    email: str | None = None
    skills: list[str] = []
    years_experience: float | None = Field(default=None, ge=0, le=60)


class SupportEmail(BaseModel):
    customer: str | None = None
    topic: Literal["billing", "bug", "feature_request", "account", "other"]
    urgency: Literal["low", "normal", "high"]
    summary: str


SCHEMAS: dict[str, type[BaseModel]] = {"invoice": Invoice, "resume": Resume, "support_email": SupportEmail}

CLASSIFY = (
    "Classify the document as one of: invoice, resume, support_email, unknown. "
    'Reply with json only: {"type": "...", "confidence": 0.0 to 1.0}.'
)
EXTRACT = "Extract the data from the document as json that matches this schema. Reply with json only.\nSchema: {schema}"
REPAIR = "Your json failed validation.\nProblems: {problems}\nFix them and reply with corrected json only. Do not invent values missing from the document."


def business_checks(data: BaseModel) -> list[str]:
    """rules a schema cannot express"""
    problems = []
    if isinstance(data, Invoice):
        computed = round(sum(i.quantity * i.unit_price for i in data.items), 2)
        if abs(computed - data.total) > 0.01:
            problems.append(f"total {data.total} does not match the line items, which add up to {computed}")
        if data.issue_date > date.today():
            problems.append("issue_date is in the future")
    return problems


@dataclass
class DocResult:
    doc_type: str
    confidence: float
    data: dict[str, object] | None
    problems: list[str] = field(default_factory=list)
    repairs: int = 0
    needs_review: bool = False


@dataclass
class DocPipeline:
    llm: BaseChatModel
    max_repairs: int = 2
    min_confidence: float = 0.6

    def _ask(self, system: str, text: str) -> str:
        return str(self.llm.invoke([SystemMessage(content=system), HumanMessage(content=text)]).content)

    def classify(self, text: str) -> tuple[str, float]:
        try:
            data = extract_json(self._ask(CLASSIFY, text[:6000]))
            kind = data.get("type", "unknown")
            conf = float(data.get("confidence", 0.0))
        except (ValueError, AttributeError, TypeError):
            return "unknown", 0.0
        return (kind if kind in SCHEMAS else "unknown"), max(0.0, min(conf, 1.0))

    def process(self, text: str) -> DocResult:
        if not text.strip():
            return DocResult("unknown", 0.0, None, ["document is empty"], needs_review=True)
        kind, conf = self.classify(text)
        if kind == "unknown" or conf < self.min_confidence:
            return DocResult(kind, conf, None, ["could not tell what kind of document this is"], needs_review=True)

        schema = SCHEMAS[kind]
        raw = self._ask(EXTRACT.format(schema=schema.model_json_schema()), text)
        repairs = 0
        problems: list[str] = []
        while True:
            problems = []
            parsed: BaseModel | None = None
            try:
                parsed = schema.model_validate(extract_json(raw))
                problems = business_checks(parsed)
            except ValueError as exc:  # json errors and pydantic ValidationError both land here
                problems = _describe(exc)
            if not problems and parsed is not None:
                return DocResult(kind, conf, parsed.model_dump(mode="json"), [], repairs)
            if repairs >= self.max_repairs:
                return DocResult(kind, conf, None, problems, repairs, needs_review=True)
            repairs += 1
            raw = self._ask(REPAIR.format(problems="; ".join(problems)), f"Document:\n{text}\n\nPrevious json:\n{raw}")


def _describe(exc: ValueError) -> list[str]:
    if isinstance(exc, ValidationError):
        return [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
    return [f"output was not valid json ({exc})"]

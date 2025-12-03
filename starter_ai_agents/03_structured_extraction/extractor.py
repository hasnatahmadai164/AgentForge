from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, Field, ValidationError

from agentforge.utils.json_utils import extract_json


class LineItem(BaseModel):
    description: str
    quantity: float = Field(gt=0)
    unit_price: float = Field(ge=0)


class Invoice(BaseModel):
    vendor: str
    invoice_number: str | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    items: list[LineItem] = Field(min_length=1)
    total: float | None = None

    @property
    def computed_total(self) -> float:
        return round(sum(i.quantity * i.unit_price for i in self.items), 2)


PROMPT = """Extract the invoice from the text below as json that matches this schema.
Reply with json only, no commentary.

Schema:
{schema}

Text:
{text}
"""

REPAIR = """Your last answer was not valid.
Problems: {problems}

Fix them and reply with corrected json only.
"""


@dataclass
class Extraction:
    invoice: Invoice | None
    attempts: int
    issues: list[str] = field(default_factory=list)


class Extractor:
    def __init__(self, llm: BaseChatModel, max_attempts: int = 3):
        self.llm = llm
        self.max_attempts = max_attempts

    def extract(self, text: str) -> Extraction:
        """plain json mode with a repair loop, works on models without native structured output"""
        schema = Invoice.model_json_schema()
        messages: list[tuple[str, str]] = [("human", PROMPT.format(schema=schema, text=text))]
        problems = ""
        for attempt in range(1, self.max_attempts + 1):
            reply = str(self.llm.invoke(messages).content)
            try:
                invoice = Invoice.model_validate(extract_json(reply))
            except (ValueError, ValidationError) as exc:
                problems = self._describe(exc)
                messages += [("ai", reply), ("human", REPAIR.format(problems=problems))]
                continue
            return Extraction(invoice, attempt, self.sanity_check(invoice))
        return Extraction(None, self.max_attempts, [f"gave up: {problems}"])

    def extract_structured(self, text: str) -> Invoice:
        """same task using the provider's native structured output"""
        runnable = self.llm.with_structured_output(Invoice)
        return runnable.invoke(PROMPT.format(schema="(see tool schema)", text=text))  # type: ignore[return-value]

    @staticmethod
    def sanity_check(invoice: Invoice) -> list[str]:
        issues = []
        if invoice.total is not None and abs(invoice.total - invoice.computed_total) > 0.01:
            issues.append(f"total {invoice.total} does not match items sum {invoice.computed_total}")
        return issues

    @staticmethod
    def _describe(exc: Exception) -> str:
        if isinstance(exc, ValidationError):
            return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        return str(exc)

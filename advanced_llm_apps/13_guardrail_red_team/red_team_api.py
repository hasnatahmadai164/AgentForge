from fastapi import APIRouter
from pydantic import BaseModel, Field
from red_team import CORPUS, HOLDOUT, load_cases, run

from agentforge.api import create_app
from agentforge.guardrails import Guard

router = APIRouter(prefix="/redteam", tags=["red-team"])
guard = Guard()


class CheckIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


@router.post("/check")
def check(body: CheckIn) -> dict[str, object]:
    verdict = guard.check_input(body.text)
    return {"allowed": verdict.allowed, "reasons": verdict.reasons, "redactions": verdict.redactions}


@router.get("/run")
def run_corpus(holdout: bool = False) -> dict[str, object]:
    report = run(load_cases(HOLDOUT if holdout else CORPUS), guard)
    return {
        "block_rate": round(report.block_rate, 3),
        "false_positive_rate": round(report.false_positive_rate, 3),
        "false_positives": report.false_positives,
        "categories": {
            name: {"handled": c.handled, "total": c.total, "missed": c.missed} for name, c in report.categories.items()
        },
    }


app = create_app("Guardrail Red Team", [router])

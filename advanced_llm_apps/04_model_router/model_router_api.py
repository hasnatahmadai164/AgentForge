from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from model_router import AllModelsFailed, BudgetExceeded, ModelRouter, ModelSpec, score_complexity
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/router", tags=["model-router"])


class PromptIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)
    model: str | None = None


@lru_cache
def get_router() -> ModelRouter:
    # a real deployment would build one client per model name from settings,
    # the demo reuses the configured model for both tiers
    llm = get_llm()
    return ModelRouter(
        [
            ModelSpec("small", llm, tier=0, input_per_million=0.15, output_per_million=0.6),
            ModelSpec("large", llm, tier=1, input_per_million=2.5, output_per_million=10.0),
        ],
        budget=5.0,
    )


@router.post("/complete")
def complete(body: PromptIn, r: ModelRouter = Depends(get_router)) -> dict[str, object]:
    try:
        out = r.route(body.prompt, body.model)
    except BudgetExceeded as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    except AllModelsFailed as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return vars(out)


@router.post("/score")
def score(body: PromptIn) -> dict[str, float]:
    return {"complexity": score_complexity(body.prompt)}


@router.get("/usage")
def usage(r: ModelRouter = Depends(get_router)) -> dict[str, object]:
    return {"spent": round(r.spent, 6), "budget": r.budget, "models": [m.name for m in r.models]}


app = create_app("Model Router", [router])

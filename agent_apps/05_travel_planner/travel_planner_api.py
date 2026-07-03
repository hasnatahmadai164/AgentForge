from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from travel_planner import MAX_DAYS, TravelPlanner

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.tools.utility import weather_tool
from agentforge.utils.structured import StructuredOutputError

router = APIRouter(prefix="/travel", tags=["travel-planner"])


class PlanIn(BaseModel):
    destination: str = Field(min_length=2, max_length=80)
    days: int = Field(ge=1, le=MAX_DAYS)
    budget: float = Field(gt=0, le=1_000_000)
    interests: list[str] = Field(default_factory=list, max_length=8)
    travelers: int = Field(default=1, ge=1, le=20)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


@lru_cache
def get_planner() -> TravelPlanner:
    return TravelPlanner(get_llm(), weather_tool())


@router.post("/plan")
def plan(body: PlanIn, planner: TravelPlanner = Depends(get_planner)) -> dict[str, object]:
    try:
        trip = planner.plan(**body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except StructuredOutputError as exc:
        raise HTTPException(status_code=502, detail="the model could not produce a valid plan") from exc
    return {
        "destination": trip.destination,
        "itinerary": trip.itinerary.model_dump(),
        "total_cost": trip.total_cost,
        "per_day": trip.per_day,
        "within_budget": trip.within_budget,
        "currency": trip.currency,
        "weather": trip.weather,
    }


app = create_app("Travel Planner", [router])

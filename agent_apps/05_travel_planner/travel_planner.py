"""Plan a trip day by day. The model proposes activities with costs, and plain code checks the
day count and adds up the budget, because models are bad at arithmetic. The weather tool is optional."""

from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from agentforge.guardrails.injection import detect_injection
from agentforge.utils.structured import ask_structured

SYSTEM = (
    "You plan trips. Reply with JSON only: "
    '{"days": [{"day": 1, "title": "...", "activities": [{"time": "morning", "name": "...", "cost": 0.0}]}], '
    '"tips": ["..."]}. Costs are per whole group, in the currency given, and must be realistic numbers. '
    "Give exactly the number of days asked for. Keep every day to 2 to 4 activities. "
    "Match the traveler interests and keep the total under the budget."
)
MAX_DAYS = 14


class Activity(BaseModel):
    time: str
    name: str = Field(min_length=2)
    cost: float = Field(ge=0)


class Day(BaseModel):
    day: int = Field(ge=1)
    title: str
    activities: list[Activity] = Field(min_length=1, max_length=6)


class Itinerary(BaseModel):
    days: list[Day] = Field(min_length=1)
    tips: list[str] = Field(default_factory=list)


@dataclass
class Trip:
    destination: str
    days: int
    budget: float
    currency: str
    itinerary: Itinerary
    total_cost: float
    within_budget: bool
    per_day: list[float] = field(default_factory=list)
    weather: str = ""


def total_cost(itinerary: Itinerary) -> float:
    return round(sum(a.cost for d in itinerary.days for a in d.activities), 2)


class TravelPlanner:
    def __init__(self, llm: BaseChatModel, weather: BaseTool | None = None):
        self.llm, self.weather = llm, weather

    def _weather_note(self, destination: str) -> str:
        if self.weather is None:
            return ""
        note = str(self.weather.invoke({"city": destination}))
        return "" if note.startswith("error") else note

    def plan(
        self,
        destination: str,
        days: int,
        budget: float,
        interests: list[str] | None = None,
        travelers: int = 1,
        currency: str = "USD",
    ) -> Trip:
        if not 1 <= days <= MAX_DAYS:
            raise ValueError(f"days must be between 1 and {MAX_DAYS}")
        if budget <= 0 or travelers < 1:
            raise ValueError("budget and travelers must be positive")
        if detect_injection(" ".join([destination, *(interests or [])])).flagged:
            raise ValueError("that request looks like an attempt to change my instructions")
        weather = self._weather_note(destination)

        def check(it: Itinerary) -> str | None:
            if [d.day for d in it.days] != list(range(1, days + 1)):
                return f"the plan needs exactly {days} days numbered 1 to {days}"
            cost = total_cost(it)
            if cost > budget:
                return (
                    f"the total cost is {cost} {currency} which is over the budget of {budget}. Cut or swap activities."
                )
            return None

        brief = (
            f"Destination: {destination}\nDays: {days}\nTravelers: {travelers}\nBudget for the group: {budget} {currency}\n"
            f"Interests: {', '.join(interests or ['general sightseeing'])}\nCurrent weather: {weather or 'unknown'}"
        )
        itinerary = ask_structured(self.llm, SYSTEM, brief, Itinerary, retries=2, check=check)
        cost = total_cost(itinerary)
        return Trip(
            destination, days, budget, currency, itinerary, cost, cost <= budget,
            [round(sum(a.cost for a in d.activities), 2) for d in itinerary.days], weather,
        )  # fmt: skip

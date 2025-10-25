"""Small everyday tools: weather, time zones, unit conversion, money maths, todos, reminders and recipes."""

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import ToolHttp, safe

WMO = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers", 81: "rain showers", 82: "violent showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "thunderstorm with hail",
}  # fmt: skip


def weather_tool(http: ToolHttp | None = None) -> BaseTool:
    """uses Open-Meteo, which needs no api key"""
    client = http or ToolHttp()

    @tool
    @safe
    def get_weather(city: str) -> str:
        """Get the current weather for a city."""
        geo = client.json(
            "GET", "https://geocoding-api.open-meteo.com/v1/search", params={"name": city, "count": 1, "format": "json"}
        )
        places = geo.get("results") or []
        if not places:
            return f"could not find a place called {city}"
        place = places[0]
        data = client.json(
            "GET",
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
                "timezone": "auto",
            },
        )
        cur = data.get("current") or {}
        return (
            f"{place.get('name')}, {place.get('country', '')}: {WMO.get(cur.get('weather_code') or -1, 'unknown conditions')}, "
            f"{cur.get('temperature_2m')} C, humidity {cur.get('relative_humidity_2m')}%, wind {cur.get('wind_speed_10m')} km/h"
        )

    return get_weather


@tool
@safe
def time_in_zone(timezone: str) -> str:
    """Get the current local time in an IANA time zone such as Asia/Karachi or America/New_York."""
    try:
        now = datetime.now(ZoneInfo(timezone))
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ToolExecutionError(f"unknown time zone {timezone}") from exc
    return now.strftime("%A %H:%M (UTC%z)")


# every unit is stored as a factor to a base unit, temperature is handled on its own
_LINEAR = {
    "length": {"m": 1.0, "km": 1000.0, "cm": 0.01, "mm": 0.001, "mi": 1609.344, "ft": 0.3048, "in": 0.0254, "yd": 0.9144},
    "mass": {"kg": 1.0, "g": 0.001, "lb": 0.45359237, "oz": 0.028349523125},
    "volume": {"l": 1.0, "ml": 0.001, "gal": 3.785411784, "cup": 0.2365882365},
}  # fmt: skip


def convert_units(value: float, src: str, dst: str) -> float:
    a, b = src.lower(), dst.lower()
    temps = {"c", "f", "k"}
    if a in temps and b in temps:
        celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[a]
        return {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[b]
    for units in _LINEAR.values():
        if a in units and b in units:
            return value * units[a] / units[b]
    raise ToolExecutionError(f"cannot convert {src} to {dst}")


@tool
@safe
def unit_convert(value: float, from_unit: str, to_unit: str) -> str:
    """Convert between units of length (m, km, cm, mm, mi, ft, in, yd), mass (kg, g, lb, oz),
    volume (l, ml, gal, cup) or temperature (c, f, k)."""
    return f"{convert_units(value, from_unit, to_unit):.4g} {to_unit}"


@tool
@safe
def calculate_tip(bill: float, tip_percent: float = 15, people: int = 1) -> str:
    """Work out the tip and the total, optionally split between several people."""
    if bill < 0 or tip_percent < 0 or people < 1:
        raise ToolExecutionError("bill and tip cannot be negative and people must be at least 1")
    tip = bill * tip_percent / 100
    total = bill + tip
    return f"tip {tip:.2f}, total {total:.2f}, each of {people} pays {total / people:.2f}"


@tool
@safe
def compound_interest(principal: float, annual_rate_percent: float, years: float, times_per_year: int = 12) -> str:
    """Grow a principal with compound interest. Gives the final amount and the interest earned."""
    if principal < 0 or years < 0 or times_per_year < 1 or years > 200:
        raise ToolExecutionError("check the inputs: no negatives, years up to 200, at least one period per year")
    rate = annual_rate_percent / 100 / times_per_year
    final = principal * (1 + rate) ** (times_per_year * years)
    return f"final amount {final:,.2f}, interest earned {final - principal:,.2f}"


@tool
@safe
def shape_area(shape: str, a: float, b: float = 0) -> str:
    """Area of a circle (a is the radius), rectangle (a and b are the sides) or triangle (a is base, b is height)."""
    if a < 0 or b < 0:
        raise ToolExecutionError("sizes cannot be negative")
    kind = shape.lower()
    if kind == "circle":
        return f"{math.pi * a * a:.4f}"
    if kind == "rectangle":
        return f"{a * b:.4f}"
    if kind == "triangle":
        return f"{a * b / 2:.4f}"
    raise ToolExecutionError("shape must be circle, rectangle or triangle")


@dataclass
class TodoList:
    items: list[dict[str, object]] = field(default_factory=list)
    limit: int = 100

    def tools(self) -> list[BaseTool]:
        @tool
        @safe
        def add_todo(text: str) -> str:
            """Add an item to the todo list."""
            if len(self.items) >= self.limit:
                raise ToolExecutionError("the todo list is full")
            self.items.append({"id": len(self.items) + 1, "text": text.strip()[:200], "done": False})
            return f"added todo {len(self.items)}"

        @tool
        @safe
        def list_todos() -> str:
            """Show all todos and which ones are done."""
            if not self.items:
                return "the todo list is empty"
            return "\n".join(f"{i['id']}. [{'x' if i['done'] else ' '}] {i['text']}" for i in self.items)

        @tool
        @safe
        def complete_todo(todo_id: int) -> str:
            """Mark a todo as done by its number."""
            for item in self.items:
                if item["id"] == todo_id:
                    item["done"] = True
                    return f"todo {todo_id} is done"
            raise ToolExecutionError(f"no todo with number {todo_id}")

        return [add_todo, list_todos, complete_todo]


@dataclass
class Reminders:
    """keeps reminders and says which are due. something else has to call due() on a schedule"""

    clock: Callable[[], float] = time.time
    items: list[dict[str, object]] = field(default_factory=list)

    def due(self) -> list[str]:
        now = self.clock()
        ready = [str(r["text"]) for r in self.items if not r["fired"] and float(r["at"]) <= now]  # type: ignore[arg-type]
        for r in self.items:
            if float(r["at"]) <= now:  # type: ignore[arg-type]
                r["fired"] = True
        return ready

    def tools(self) -> list[BaseTool]:
        @tool
        @safe
        def set_reminder(text: str, minutes_from_now: float) -> str:
            """Set a reminder that becomes due after the given number of minutes."""
            if not 0 < minutes_from_now <= 60 * 24 * 30:
                raise ToolExecutionError("minutes must be between 0 and 43200")
            self.items.append({"text": text.strip()[:200], "at": self.clock() + minutes_from_now * 60, "fired": False})
            return f"reminder set for {minutes_from_now:g} minutes from now"

        @tool
        @safe
        def list_reminders() -> str:
            """List reminders that have not fired yet."""
            now = self.clock()
            pending = [r for r in self.items if not r["fired"]]
            if not pending:
                return "no pending reminders"
            return "\n".join(f"in {max(0, (float(r['at']) - now) / 60):.0f} min: {r['text']}" for r in pending)  # type: ignore[arg-type]

        return [set_reminder, list_reminders]


def recipe_search_tool(http: ToolHttp | None = None) -> BaseTool:
    """uses TheMealDB, which needs no key"""
    client = http or ToolHttp()

    @tool
    @safe
    def search_recipes(dish: str) -> str:
        """Find recipes by dish name and return ingredients and instructions."""
        data = client.json("GET", "https://www.themealdb.com/api/json/v1/1/search.php", params={"s": dish})
        meals = data.get("meals") or []
        if not meals:
            return f"no recipes found for {dish}"
        out = []
        for m in meals[:2]:
            ings = [
                f"{(m.get(f'strMeasure{i}') or '').strip()} {m[f'strIngredient{i}'].strip()}".strip()
                for i in range(1, 21)
                if (m.get(f"strIngredient{i}") or "").strip()
            ]
            out.append(
                f"{m.get('strMeal')} ({m.get('strCategory')}, {m.get('strArea')})\n"
                f"ingredients: {', '.join(ings)}\n{(m.get('strInstructions') or '')[:700]}"
            )
        return "\n\n".join(out)

    return search_recipes


def utility_tools() -> list[BaseTool]:
    return [time_in_zone, unit_convert, calculate_tip, compound_interest, shape_area]

import httpx
import pytest
from langchain_core.documents import Document

from agentforge.rag.retrievers import BM25Retriever
from agentforge.tools.http import ToolHttp
from agentforge.tools.retrieval import retriever_tool
from agentforge.tools.utility import (
    Reminders,
    TodoList,
    calculate_tip,
    compound_interest,
    convert_units,
    recipe_search_tool,
    shape_area,
    time_in_zone,
    unit_convert,
    weather_tool,
)


def http_with(handler):
    return ToolHttp(httpx.Client(transport=httpx.MockTransport(handler)))


def test_weather_two_calls():
    def handler(request):
        if request.url.host == "geocoding-api.open-meteo.com":
            return httpx.Response(
                200, json={"results": [{"name": "Lahore", "country": "Pakistan", "latitude": 31.5, "longitude": 74.3}]}
            )
        assert request.url.params["latitude"] == "31.5"
        return httpx.Response(
            200,
            json={
                "current": {
                    "temperature_2m": 28.4,
                    "relative_humidity_2m": 40,
                    "wind_speed_10m": 9.5,
                    "weather_code": 2,
                }
            },
        )

    out = weather_tool(http_with(handler)).invoke({"city": "Lahore"})
    assert out == "Lahore, Pakistan: partly cloudy, 28.4 C, humidity 40%, wind 9.5 km/h"


def test_weather_unknown_city():
    out = weather_tool(http_with(lambda r: httpx.Response(200, json={}))).invoke({"city": "Nowhereville"})
    assert "could not find" in out


def test_time_zone():
    assert "UTC+0500" in time_in_zone.invoke({"timezone": "Asia/Karachi"})
    assert time_in_zone.invoke({"timezone": "Mars/Base"}) == "error: unknown time zone Mars/Base"


@pytest.mark.parametrize(
    "value, src, dst, expected",
    [
        (1, "km", "mi", 0.621371),
        (100, "c", "f", 212),
        (32, "f", "c", 0),
        (0, "c", "k", 273.15),
        (2.2046, "lb", "kg", 1.0),
        (1, "gal", "l", 3.7854),
    ],
)
def test_unit_conversion(value, src, dst, expected):
    assert convert_units(value, src, dst) == pytest.approx(expected, rel=1e-3, abs=1e-3)


def test_unit_convert_rejects_mixed_kinds():
    assert unit_convert.invoke({"value": 1, "from_unit": "kg", "to_unit": "km"}) == "error: cannot convert kg to km"


def test_money_and_shapes():
    assert (
        calculate_tip.invoke({"bill": 80, "tip_percent": 20, "people": 4})
        == "tip 16.00, total 96.00, each of 4 pays 24.00"
    )
    assert calculate_tip.invoke({"bill": -1}).startswith("error")
    assert compound_interest.invoke(
        {"principal": 1000, "annual_rate_percent": 12, "years": 1, "times_per_year": 12}
    ) == ("final amount 1,126.83, interest earned 126.83")
    assert shape_area.invoke({"shape": "circle", "a": 2}) == "12.5664"
    assert shape_area.invoke({"shape": "triangle", "a": 4, "b": 5}) == "10.0000"
    assert shape_area.invoke({"shape": "hexagon", "a": 1}).startswith("error")


def test_todo_list_flow():
    todos = TodoList(limit=2)
    add, show, done = todos.tools()
    assert show.invoke({}) == "the todo list is empty"
    add.invoke({"text": "buy milk"})
    add.invoke({"text": "call mum"})
    assert add.invoke({"text": "third"}) == "error: the todo list is full"
    assert done.invoke({"todo_id": 2}) == "todo 2 is done"
    assert show.invoke({}) == "1. [ ] buy milk\n2. [x] call mum"
    assert done.invoke({"todo_id": 9}).startswith("error")


def test_reminders_become_due_once():
    now = {"t": 1000.0}
    r = Reminders(clock=lambda: now["t"])
    set_reminder, listing = r.tools()
    set_reminder.invoke({"text": "stand up", "minutes_from_now": 10})
    assert listing.invoke({}) == "in 10 min: stand up"
    assert r.due() == []
    now["t"] += 601
    assert r.due() == ["stand up"] and r.due() == []
    assert listing.invoke({}) == "no pending reminders"
    assert set_reminder.invoke({"text": "x", "minutes_from_now": -5}).startswith("error")


def test_recipes():
    meal = {"strMeal": "Pancakes", "strCategory": "Dessert", "strArea": "American", "strInstructions": "Mix and fry.",
            "strIngredient1": "Flour", "strMeasure1": "1 cup", "strIngredient2": "Egg", "strMeasure2": "2", "strIngredient3": ""}  # fmt: skip
    tool = recipe_search_tool(http_with(lambda r: httpx.Response(200, json={"meals": [meal]})))
    out = tool.invoke({"dish": "pancakes"})
    assert "Pancakes (Dessert, American)" in out and "ingredients: 1 cup Flour, 2 Egg" in out
    none = recipe_search_tool(http_with(lambda r: httpx.Response(200, json={"meals": None})))
    assert none.invoke({"dish": "zzz"}) == "no recipes found for zzz"


def test_retriever_tool_returns_numbered_context():
    docs = [
        Document(page_content="Camels store fat in humps.", metadata={"source": "a.md"}),
        Document(page_content="Penguins swim.", metadata={"source": "b.md"}),
    ]
    tool = retriever_tool(BM25Retriever(docs=docs), "animal_kb", "Search animal facts")
    out = tool.invoke({"query": "camels humps"})
    assert "[1]" in out and "a.md" in out and tool.name == "animal_kb"
    assert tool.invoke({"query": "qqqq"}) == "nothing relevant found in the knowledge base"

# Travel Planner

Plan a trip day by day for a budget. The model proposes activities with costs, and plain code checks the number of days and adds up the money.

## What you will learn

- Letting code do the arithmetic and the model do the planning
- Sending a plan back for repair when it breaks a rule
- Using a weather tool as optional context

## How it works

The reply must be an itinerary with exactly the requested days. The total is computed in code and compared with the budget. If the plan is over budget the model sees the real total and has to cut activities, up to a retry limit.

## Run it

```bash
pip install -e ../..
cd agent_apps/05_travel_planner
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn travel_planner_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/travel/plan -H 'content-type: application/json' -d '{"destination": "Lisbon", "days": 3, "budget": 600, "interests": ["food", "history"]}'
```

## Files

- `travel_planner.py`: planner with day and budget checks
- `travel_planner_api.py`: plan route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_apps/05_travel_planner
```

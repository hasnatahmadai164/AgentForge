# Scheduled Digest Agent

An agent that wakes up on an interval, collects items, writes a short digest with a model and delivers it to one or more sinks. It survives failures instead of dying on the first one.

## What you will learn

- Running a long lived loop inside a FastAPI app
- Backoff with jitter after failures, and resetting after recovery
- Skipping overlapping runs and testing time without real sleeping

## How it works

The loop calls run_once, then sleeps for the interval. After failures the delay drops to a short exponential backoff so the agent retries soon, not an hour later. Clock and sleep are injected so tests run instantly.

## Run it

```bash
pip install -e ../..
cd always_on_agents/01_scheduled_digest_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn digest_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/digest/items -H 'content-type: application/json' -d '{"items": ["deploy finished", "two tests flaky"]}'
curl -s -X POST localhost:8000/digest/run-now
```

## Files

- `digest_agent.py`: the agent, stats and sinks
- `digest_agent_api.py`: routes and the background loop
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest always_on_agents/01_scheduled_digest_agent
```

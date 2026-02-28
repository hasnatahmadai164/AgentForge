# Reflection Agent

A writer model drafts, a critic scores and lists problems, and the writer revises until the score passes or the round budget runs out. The critic can be a different, stronger model.

## What you will learn

- Generator and critic loops
- Using a separate model as the critic
- Stopping criteria so reflection cannot run forever

## How it works

The graph alternates write and critique. The revise prompt contains the previous draft and the critic's exact issues. The response includes the score history so you can see whether the loop is actually improving anything.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/03_reflection_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn reflection_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/reflect/run -H 'content-type: application/json' -d '{"task": "write a product blurb for a reusable water bottle"}'
```

## Files

- `reflection.py`: writer, critic and the loop
- `reflection_api.py`: route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/03_reflection_agent
```

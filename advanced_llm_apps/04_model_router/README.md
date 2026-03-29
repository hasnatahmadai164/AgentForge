# Model Router

Route simple prompts to a cheap model and hard ones to a strong one, fall back to other models when a provider fails, and stop when a budget is spent.

## What you will learn

- Cost aware routing with a cheap complexity heuristic
- Fallback chains and what to record when they trigger
- Budgets as a hard safety limit

## How it works

A scorer looks at length, hard words and code hints. The router tries the preferred tier first and then the nearest tiers outwards. Every attempt is recorded in the result, so you can see when the cheap model failed and the expensive one rescued it.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/04_model_router
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn model_router_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/router/complete -H 'content-type: application/json' -d '{"prompt": "compare these two architectures step by step"}'
```

## Files

- `model_router.py`: scoring, fallback and budget
- `model_router_api.py`: complete, score and usage routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/04_model_router
```

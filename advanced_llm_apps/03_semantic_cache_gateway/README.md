# Semantic Cache Gateway

A gateway in front of a model that answers repeat and near repeat questions from a cache. Tracks hit rate so you can see whether it saves money.

## What you will learn

- Exact versus semantic cache hits
- Choosing a similarity threshold and why it is risky
- TTL, capacity limits and keying on the system prompt

## How it works

Exact matches use a hash of the normalized question. Otherwise the closest cached question is found by cosine similarity and used only above the threshold. Empty answers are never stored, and a different system prompt is a different cache scope.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/03_semantic_cache_gateway
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn semantic_cache_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/gateway/ask -H 'content-type: application/json' -d '{"question": "what is the capital of France?"}'
curl -s localhost:8000/gateway/stats
```

## Files

- `semantic_cache.py`: cache, stats and gateway
- `semantic_cache_api.py`: ask, stats and clear routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/03_semantic_cache_gateway
```

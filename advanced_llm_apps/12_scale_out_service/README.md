# Scale Out Service

A knowledge service whose state lives outside the process, so you can run many replicas behind a load balancer. Redis holds the answer cache, the rate limit and the job queue, and Postgres holds chat history and the pgvector index.

## What you will learn

- Which state has to be shared when you run more than one copy of a service
- Cache keys that include a knowledge version, so an ingest invalidates old answers on every replica
- Reliable queues with visibility timeouts and dead letters, on Redis and on Postgres with SKIP LOCKED

## How it works

A small backend layer chooses memory, Redis or Postgres from two settings, AGENTFORGE_REDIS_URL and AGENTFORGE_DATABASE_URL, and falls back to in process stores when they are empty. Uploads are queued and worked off by any replica, ingesting the same source twice replaces it instead of duplicating it.

## Run it

```bash
pip install -e "../..[redis,postgres]"
cd advanced_llm_apps/12_scale_out_service
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
AGENTFORGE_REDIS_URL=redis://localhost:6379/0 AGENTFORGE_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/agentforge uvicorn scale_out_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/scale/documents -H 'content-type: application/json' -d '{"source": "ferry.md", "text": "The ferry leaves at nine. Tickets cost twelve euros."}'
curl -s -X POST localhost:8000/scale/ask -H 'content-type: application/json' -d '{"question": "When does the ferry leave?"}'
curl -s localhost:8000/scale/stats
```

## Files

- `scale_out.py`: the service on top of the shared backends
- `scale_out_api.py`: document, ask, chat and stats routes plus the queue worker
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/12_scale_out_service
```

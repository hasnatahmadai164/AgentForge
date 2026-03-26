# Long Term Memory Service

A memory layer for assistants. Durable facts are extracted from conversations, stored per user and recalled by similarity on later turns. Users can list and delete what is remembered.

## What you will learn

- What deserves to be remembered and what does not
- Deduplicating memories with embeddings
- Per user isolation and the right to forget

## How it works

After each reply a second model call extracts facts as json. Each fact is embedded and compared with existing ones, and near duplicates are dropped. Recall happens before the answer, so a new fact never shadows the question that produced it.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/02_long_term_memory_service
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn memory_service_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/memory/chat -H 'content-type: application/json' -d '{"user_id": "ann", "message": "I am vegetarian and live in Lisbon"}'
curl -s localhost:8000/memory/ann
```

## Files

- `memory_service.py`: sqlite memory store and the assistant
- `memory_service_api.py`: chat, list and forget routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/02_long_term_memory_service
```

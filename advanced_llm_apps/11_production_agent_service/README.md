# Production Agent Service

A capstone template that wires the pieces together: guardrails, persistent sessions, a tool loop with step limits, usage tracking and server sent event streaming behind the shared API layer.

## What you will learn

- How the production pieces fit together
- Storing guarded text so redacted data never reaches the database
- Streaming tool calls and results as events

## How it works

The service checks input, loads a windowed history, runs the tool graph with a recursion limit, scrubs the answer and stores both turns. Auth, rate limiting, request ids and error handling come from the shared create_app helper.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/11_production_agent_service
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn agent_service_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/agent/chat -H 'content-type: application/json' -d '{"session_id": "demo", "message": "what is 18 percent of 2450?"}'
curl -N -X POST localhost:8000/agent/chat/stream -H 'content-type: application/json' -d '{"session_id": "demo", "message": "and 20 percent?"}'
```

## Files

- `agent_service.py`: the service
- `agent_service_api.py`: chat, stream and session routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/11_production_agent_service
```

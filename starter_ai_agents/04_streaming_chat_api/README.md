# Streaming Chat API

Server sent events streaming for chat, with time to first token, token counts and cancellation when the client disconnects.

## What you will learn

- Streaming tokens from a chat model over SSE
- Measuring time to first token
- Not wasting tokens after the client leaves

## How it works

The model is consumed with `astream`. Each chunk becomes an SSE event, and a final event reports usage and timings. Before every yield the generator checks whether the client is still connected.

## Run it

```bash
pip install -e ../..
cd starter_ai_agents/04_streaming_chat_api
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn stream_chat_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -N -X POST localhost:8000/stream -H 'content-type: application/json' -d '{"message": "explain rag in two sentences"}'
```

## Files

- `stream_chat.py`: async event generator and sse wrapper
- `stream_chat_api.py`: streaming fastapi route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest starter_ai_agents/04_streaming_chat_api
```

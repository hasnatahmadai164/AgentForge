# Chat With Memory

A chat API that remembers each user across requests and restarts. Messages live in sqlite, and only a sliding window of recent turns is sent to the model.

## What you will learn

- Wiring `RunnableWithMessageHistory` to a persistent store
- Trimming history so prompts stay small and cheap
- Keeping sessions isolated from each other

## How it works

Every request loads the session history from sqlite, trims it to the last N turns, fills a prompt template and calls the model. The new turn is written back afterwards, so the full log is never lost even though the model only sees a window.

## Run it

```bash
pip install -e ../..
cd starter_ai_agents/01_chat_with_memory
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn chat_memory_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/chat/alice -H 'content-type: application/json' -d '{"message": "my name is sam"}'
curl -s -X POST localhost:8000/chat/alice -H 'content-type: application/json' -d '{"message": "what is my name?"}'
```

## Files

- `chat_memory.py`: the chat class and prompt
- `chat_memory_api.py`: fastapi routes for chat, history and reset
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest starter_ai_agents/01_chat_with_memory
```

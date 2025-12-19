# Conversational RAG

Make follow up questions work by rewriting them into standalone queries using the chat history before retrieval.

## What you will learn

- Why 'and how much does it cost?' fails in a retriever
- Condensing a question with recent history
- Keeping per user session state with a bounded history

## How it works

Each session keeps a short deque of recent turns. When a follow up arrives it is rewritten into a standalone question, that question is used for retrieval, and the original wording is stored in history. The response includes the rewritten question so you can debug it.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/04_conversational_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn conversational_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/convo/alice/ask -H 'content-type: application/json' -d '{"question": "what does the free plan allow?"}'
curl -s -X POST localhost:8000/convo/alice/ask -H 'content-type: application/json' -d '{"question": "and the team plan?"}'
```

## Files

- `conversational_rag.py`: history aware pipeline
- `conversational_rag_api.py`: session routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/04_conversational_rag
```

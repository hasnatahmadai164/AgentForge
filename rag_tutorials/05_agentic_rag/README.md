# Agentic RAG

A LangGraph agent that decides whether to retrieve at all, grades what it found, rewrites the query when results are poor, and gives up honestly after a few tries.

## What you will learn

- Routing between direct answers and retrieval
- Grading retrieved context and looping with a rewrite
- Putting hard limits on agent loops
- Returning a trace of every node that ran

## How it works

The graph starts with a router node. Retrieval questions go through retrieve, grade and either generate or rewrite, with an attempt counter that ends the loop. Every node appends to a trace list so you can see exactly what the agent did for a question.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/05_agentic_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn agentic_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/agentic/ask -H 'content-type: application/json' -d '{"question": "how long are raw events kept?"}'
```

## Files

- `agentic_rag.py`: the langgraph state machine
- `agentic_rag_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/05_agentic_rag
```

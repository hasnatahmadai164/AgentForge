# Self RAG

The model checks its own work: is the answer grounded in the context, and does it actually answer the question? Failures trigger regeneration or a new search.

## What you will learn

- Reflection steps inside a retrieval graph
- Separating grounded from useful
- Capping regeneration and rewrite loops

## How it works

After each answer two checks run. An ungrounded answer is regenerated, and an answer that misses the question causes a rewritten search. Both loops have caps so the graph always terminates. The response lists every reflection decision.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/07_self_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn self_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/selfrag/ask -H 'content-type: application/json' -d '{"question": "when did voyager 1 leave the heliosphere?"}'
```

## Files

- `self_rag.py`: graph with reflection nodes
- `self_rag_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/07_self_rag
```

# Corrective RAG

Grade every retrieved passage, drop the irrelevant ones, and fall back to another search source when not enough good context is left.

## What you will learn

- Per document relevance grading with a json reply
- Deciding when retrieval failed
- Plugging in an external search function as a fallback

## How it works

After retrieval a grader marks each passage relevant or not. If fewer than the minimum survive, the question is rewritten into a search query and the fallback search function is called. If a grader reply is malformed, all passages are kept rather than throwing away good context.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/06_corrective_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn corrective_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/crag/ask -H 'content-type: application/json' -d '{"question": "does orbit support sso?"}'
```

## Files

- `corrective_rag.py`: graph with grading and fallback
- `corrective_rag_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/06_corrective_rag
```

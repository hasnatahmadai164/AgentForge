# Basic RAG

The smallest useful retrieval augmented generation pipeline: load documents, split them, embed them, retrieve the closest chunks and answer with citations.

## What you will learn

- How chunk size and overlap affect retrieval
- Building a cited answer prompt that admits when it does not know
- Keeping the pipeline in one small class you can read in five minutes

## How it works

Documents are split into overlapping chunks with stable ids and stored in a vector store. At question time the top chunks are numbered, shown to the model, and the answer carries those numbers so you can trace every claim back to a source. An empty index never calls the model at all.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/01_basic_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn basic_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/rag/ingest -H 'content-type: application/json' -d '{"texts": ["The free plan allows 100 requests per minute."]}'
curl -s -X POST localhost:8000/rag/ask -H 'content-type: application/json' -d '{"question": "what is the free plan rate limit?"}'
```

## Files

- `basic_rag.py`: the pipeline class
- `basic_rag_api.py`: ingest and ask routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/01_basic_rag
```

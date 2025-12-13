# Hybrid Search RAG

Combine dense vector search with BM25 keyword search using reciprocal rank fusion, so both meaning and exact terms like error codes are found.

## What you will learn

- Why embeddings alone miss ids, names and error codes
- Reciprocal rank fusion and how weights change the mix
- Inspecting what each retriever returned with a trace endpoint

## How it works

Two retrievers run on the same chunks. Their ranked lists are merged with reciprocal rank fusion, so a chunk that shows up high in both lists beats one that only one retriever liked. The trace endpoint shows each list side by side.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/02_hybrid_search_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn hybrid_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/hybrid/ingest -H 'content-type: application/json' -d '{"texts": ["Error E4021 means the upload token expired."]}'
curl -s 'localhost:8000/hybrid/trace?question=E4021'
```

## Files

- `hybrid_rag.py`: bm25 plus vector retrieval with fusion
- `hybrid_rag_api.py`: routes with a mode switch and a trace endpoint
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/02_hybrid_search_rag
```

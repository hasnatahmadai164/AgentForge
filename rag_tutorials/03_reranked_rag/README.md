# Reranked RAG

Fetch a wide set of candidates with cheap vector search and reorder them with a reranker before the model sees them.

## What you will learn

- The retrieve wide, rerank narrow pattern
- A free lexical reranker and a model based one
- Falling back to retriever order when the judge returns junk

## How it works

The vector store returns twelve candidates. A reranker scores them against the question and only the best four go into the prompt. The model reranker asks for json scores and quietly keeps the original order if the reply cannot be parsed.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/03_reranked_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn reranked_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/rerank/ask -H 'content-type: application/json' -d '{"question": "where do I rotate the token?", "reranker": "lexical"}'
```

## Files

- `reranked_rag.py`: retrieval with pluggable rerankers
- `reranked_rag_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/03_reranked_rag
```

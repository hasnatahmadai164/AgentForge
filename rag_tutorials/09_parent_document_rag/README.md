# Parent Document RAG

Search small chunks for precision but give the model the larger parent chunk for context.

## What you will learn

- The precision versus context trade off in chunking
- Mapping child hits back to unique parents
- Index design for two level chunking

## How it works

Documents are cut into parents, and each parent is cut again into small children that carry the parent id. Search runs over children. Hits are mapped to their parents, deduplicated in rank order, and the parents are what the model reads.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/09_parent_document_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn parent_doc_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/parent/ask -H 'content-type: application/json' -d '{"question": "how often does the passphrase rotate?"}'
```

## Files

- `parent_doc_rag.py`: two level index and retrieval
- `parent_doc_rag_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/09_parent_document_rag
```

# Local RAG With Ollama

A fully local RAG service. Chat and embeddings both come from Ollama, nothing leaves your machine, and the service checks that the models are actually pulled.

## What you will learn

- Running the same pipeline on local models
- Health checks for a local model server
- Persisting chunks so a restart does not need the original files

## How it works

Settings are forced to the ollama provider no matter what the environment says. A health route calls the Ollama tags endpoint and reports missing models. Chunks are appended to a jsonl file and re-embedded on startup.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/11_local_ollama_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
ollama pull llama3.1 && ollama pull nomic-embed-text
uvicorn local_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/local/health
```

## Files

- `local_rag.py`: ollama status check and the persistent index
- `local_rag_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/11_local_ollama_rag
```

# RAG Evaluation

Measure retrieval quality with hit rate and MRR, measure answers with token F1 and context recall, and sweep chunk sizes without spending any tokens.

## What you will learn

- Why you should evaluate retrieval separately from generation
- Hit rate at k and mean reciprocal rank
- Picking a chunk size with data instead of a guess

## How it works

A small jsonl file lists questions, reference answers and the source file that should be retrieved. The sweep rebuilds the index at several chunk sizes and reports hit rate and MRR for each, using only embeddings, so it costs almost nothing.

## Run it

```bash
pip install -e ../..
cd rag_tutorials/10_rag_evaluation
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn rag_eval_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/eval/sweep -H 'content-type: application/json' -d '{"chunk_sizes": [200, 400, 800]}'
```

## Files

- `rag_eval.py`: metrics and the sweep
- `rag_eval_api.py`: sweep route over the bundled sample docs
- `eval_cases.jsonl`: example evaluation cases
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/10_rag_evaluation
```

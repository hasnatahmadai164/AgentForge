# Batch Pipeline

Run a prompt over thousands of rows with bounded concurrency, retries and backoff. A crashed run can be restarted and only the missing rows are processed.

## What you will learn

- Async fan out with a semaphore
- Resumable jobs by appending results and skipping finished ids
- Reporting failures per row instead of failing the whole job

## How it works

Results are appended to a jsonl file one line at a time and flushed. On restart the finished ids are read back, and a torn last line from a crash is repaired before appending. Each row retries with exponential backoff and then lands in the failure report.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/06_batch_pipeline
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn batch_pipeline_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/batch/jobs -H 'content-type: application/json' -d '{"instruction": "label the sentiment", "items": [{"id": "1", "text": "loved it"}, {"id": "2", "text": "never again"}]}'
```

## Files

- `batch_pipeline.py`: reader, resumable runner and processors
- `batch_pipeline_api.py`: job submit and status routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/06_batch_pipeline
```

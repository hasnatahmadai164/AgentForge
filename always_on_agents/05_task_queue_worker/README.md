# Task Queue Worker

A persistent job queue in sqlite with retries, exponential backoff, a dead letter state, concurrent workers and graceful shutdown.

## What you will learn

- Atomic job claiming so two workers never take the same job
- Retry with backoff, and dead letters you can requeue
- Recovering jobs that were running when the process died

## How it works

Jobs are rows in sqlite. Claiming is a single update with a subquery and RETURNING. Failures reschedule the job with a growing delay until attempts run out, then it becomes dead. On start the app resets jobs stuck in running.

## Run it

```bash
pip install -e ../..
cd always_on_agents/05_task_queue_worker
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn queue_worker_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/jobs -H 'content-type: application/json' -d '{"text": "long text to summarize..."}'
curl -s localhost:8000/jobs/1
```

## Files

- `queue_worker.py`: job store and worker
- `queue_worker_api.py`: enqueue and inspect routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest always_on_agents/05_task_queue_worker
```

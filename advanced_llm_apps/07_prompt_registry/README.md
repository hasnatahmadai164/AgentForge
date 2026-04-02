# Prompt Registry

Store prompts as versioned data. Publish, roll back, render with checked variables, and run A/B experiments with sticky assignment and outcome tracking.

## What you will learn

- Why prompts should not live as strings in code
- Deterministic bucketing so a user stays in one arm
- Recording outcomes to compare versions

## How it works

Every publish creates a new version in sqlite. The active pointer moves on publish or rollback. Assignment hashes the prompt name and user key into a bucket, so the same user always sees the same version while an experiment runs.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/07_prompt_registry
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn prompt_registry_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X PUT localhost:8000/prompts/summarize -H 'content-type: application/json' -d '{"template": "Summarize this in two lines: {{text}}"}'
curl -s -X POST localhost:8000/prompts/summarize/render -H 'content-type: application/json' -d '{"variables": {"text": "hello"}}'
```

## Files

- `prompt_registry.py`: versions, experiments and outcomes
- `prompt_registry_api.py`: publish, render, rollback and experiment routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/07_prompt_registry
```

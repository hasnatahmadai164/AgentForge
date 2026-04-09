# Fine Tune Data Prep

Prepare a chat dataset for fine tuning: validate message structure, scrub personal data, drop duplicates and oversized rows, make a seeded train and validation split and write a report.

## What you will learn

- What a clean chat fine tuning dataset looks like
- Deduplicating on normalized content
- Seeded splits so results are reproducible

## How it works

Each row is checked for roles, ordering and empty messages, then scrubbed, measured in tokens and fingerprinted. Reasons for every dropped row are counted in the report, which is the quickest way to spot a broken data export.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/09_finetune_data_prep
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
python finetune_prep.py raw.jsonl out_dir
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/finetune/validate -H 'content-type: application/json' -d '{"examples": [{"messages": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]}]}'
```

## Files

- `finetune_prep.py`: validation, cleaning, splitting and the cli
- `finetune_prep_api.py`: validate and prepare routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/09_finetune_data_prep
```

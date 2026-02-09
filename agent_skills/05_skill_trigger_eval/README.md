# Skill Trigger Evaluation

Measure whether the right skill gets picked for a prompt, including prompts where no skill should fire.

## What you will learn

- Treating skill selection as a classification problem
- Precision and recall per skill
- Comparing a model router against a keyword baseline

## How it works

A jsonl file lists prompts and the skill that should fire, or null. Two choosers are scored on it: a model that sees the catalog, and a free keyword baseline. The report lists every mistake so you know which descriptions to rewrite.

## Run it

```bash
pip install -e ../..
cd agent_skills/05_skill_trigger_eval
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn skill_eval_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/trigger-eval/baseline
```

## Files

- `skill_eval.py`: choosers and metrics
- `skill_eval_api.py`: baseline and model routes
- `trigger_cases.jsonl`: labelled prompts
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_skills/05_skill_trigger_eval
```

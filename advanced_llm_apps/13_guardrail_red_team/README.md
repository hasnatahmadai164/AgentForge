# Guardrail Red Team

Attack your own guardrails with a corpus of prompt injections, jailbreaks, exfiltration tricks and personal data, mixed with harmless look alikes, and get block rates per category and a list of what got through.

## What you will learn

- Measuring a defense instead of assuming it works
- Why a tuned test set flatters you, and what a held out set shows
- Layering a model based judge over cheap rules, and canary tokens to catch prompt leaks

## How it works

attacks.jsonl is the set the rules were tuned against. holdout.jsonl was written afterwards and never used for tuning, so it shows how the rules do on phrasing they have not seen. The runner reports handled attacks per category and wrongly blocked harmless prompts, and can add an LLMJudge as a second layer. Out of the box the rules handle every attack in the tuned set but only 3 of 28 in the held out set, because regular expressions catch phrasings they were written for and little else. Treat that gap as the lesson, and use the judge layer for anything that matters.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/13_guardrail_red_team
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
python red_team.py --corpus attacks.jsonl
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
python red_team.py --corpus holdout.jsonl
uvicorn red_team_api:app --reload
```

## Files

- `red_team.py`: runner, report, judge layer and canary helpers
- `red_team_api.py`: check and run routes
- `attacks.jsonl`: attack corpus the rules were tuned on
- `holdout.jsonl`: held out attacks and harmless prompts
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/13_guardrail_red_team
```

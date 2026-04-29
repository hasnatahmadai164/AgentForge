# Meeting Notes Agent

Turn a transcript into a summary, decisions, action items and open questions. Long meetings are split and merged, and owners must be people who actually spoke.

## What you will learn

- Map and reduce for transcripts that do not fit one prompt
- Validating owners against the list of speakers
- Drafting a follow up email that only goes out through a dry run tool

## How it works

Transcripts are cut on speaker turns, each part becomes structured notes, and the parts are merged with duplicate decisions and tasks removed. An action item whose owner never spoke becomes unassigned and is listed so a person can look at it.

## Run it

```bash
pip install -e ../..
cd agent_apps/03_meeting_notes_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn meeting_notes_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/meetings/summarize -H 'content-type: application/json' -d '{"transcript": "Dana: Let us ship on Monday.\nOmar: I will finish the docs by Friday."}'
```

## Files

- `meeting_notes.py`: splitting, notes, merging and email draft
- `meeting_notes_api.py`: summarize route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_apps/03_meeting_notes_agent
```

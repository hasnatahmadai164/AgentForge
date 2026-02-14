# Email Triage Agent

Reads unseen mail, classifies it, drafts replies for the ones that need one, and sorts everything by priority. It never sends or deletes anything.

## What you will learn

- Safe automation: read only access and drafts instead of sends
- Redacting personal data before it reaches a hosted model
- Idempotency with a seen store so restarts do not repeat work

## How it works

Messages come from a mailbox interface, with an IMAP implementation that opens the folder read only and peeks at bodies. Each message is redacted, classified into a strict schema with one retry, and recorded as seen. Anything the model cannot classify is flagged for a human.

## Run it

```bash
pip install -e ../..
cd always_on_agents/02_email_triage_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
IMAP_HOST=imap.example.com IMAP_USER=me IMAP_PASSWORD=app-password uvicorn email_triage_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST 'localhost:8000/triage/run?limit=10'
```

## Files

- `email_triage.py`: mailbox, parsing, seen store and the agent
- `email_triage_api.py`: run route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest always_on_agents/02_email_triage_agent
```

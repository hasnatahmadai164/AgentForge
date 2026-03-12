# Customer Support Agent

Triage a customer message, answer from a knowledge base with citations and order facts, or escalate to a human with a ticket when policy says so.

## What you will learn

- Combining classification, retrieval and policy in one graph
- Deterministic escalation rules instead of asking the model
- Redacting personal data and refusing prompt injection up front

## How it works

A triage node classifies intent, sentiment and urgency. Retrieval pulls knowledge base sections and order facts by id. A rules node decides to answer or escalate: legal topics, angry urgent customers and questions the knowledge base cannot cover all go to a human with a generated summary.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/08_customer_support_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn support_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/support/message -H 'content-type: application/json' -d '{"message": "how long do I have to ask for a refund on my annual plan?"}'
```

## Files

- `support_agent.py`: triage, retrieval, policy and tickets
- `support_agent_api.py`: message and ticket routes
- `support_kb.md`: the knowledge base
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/08_customer_support_agent
```

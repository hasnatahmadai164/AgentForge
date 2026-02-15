# Webhook Event Agent

Receive signed webhooks, acknowledge them fast, and process them with a model in background workers. Duplicate deliveries are ignored.

## What you will learn

- Verifying HMAC signatures in constant time
- Acknowledging first and working later with an asyncio queue
- Idempotency keys and backpressure when the queue is full

## How it works

The endpoint verifies the signature over the raw body, parses the event, and puts it on a bounded queue. Worker tasks started in the app lifespan pick events up. A full queue returns 503 with Retry-After so the sender retries instead of losing data.

## Run it

```bash
pip install -e ../..
cd always_on_agents/03_webhook_event_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
WEBHOOK_SECRET=whsec uvicorn webhook_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
python - <<'PY'
import hmac, hashlib, json, urllib.request
body = json.dumps({'action': 'opened', 'issue': {'title': 'Crash', 'body': 'trace'}}).encode()
sig = 'sha256=' + hmac.new(b'whsec', body, hashlib.sha256).hexdigest()
req = urllib.request.Request('http://localhost:8000/webhooks/events', body, {'x-event-type': 'issues', 'x-delivery-id': 'd1', 'x-signature': sig})
print(urllib.request.urlopen(req).read())
PY
```

## Files

- `webhook_agent.py`: signatures, dedupe cache, queue and workers
- `webhook_agent_api.py`: receiver routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest always_on_agents/03_webhook_event_agent
```

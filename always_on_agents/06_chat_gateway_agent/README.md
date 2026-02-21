# Chat Gateway Agent

One assistant behind Telegram and Slack. Transports only translate messages, while sessions, commands, rate limits and guardrails live in one gateway class.

## What you will learn

- Separating transports from the assistant logic
- Verifying Telegram secrets and Slack signed requests with replay protection
- Ignoring bot messages so the bot never answers itself

## How it works

Webhook endpoints verify the request, parse the platform payload into a common message, and answer in a background task so the platform gets its reply fast. The gateway handles slash commands locally, rate limits per user and redacts personal data both ways.

## Run it

```bash
pip install -e ../..
cd always_on_agents/06_chat_gateway_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
TELEGRAM_WEBHOOK_SECRET=hook TELEGRAM_BOT_TOKEN=123:abc uvicorn chat_gateway_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/gateway/telegram -H 'x-telegram-bot-api-secret-token: hook' -H 'content-type: application/json' -d '{"message": {"text": "/help", "chat": {"id": 1}, "from": {"is_bot": false}}}'
```

## Files

- `chat_gateway.py`: gateway, parsers, signature check and senders
- `chat_gateway_api.py`: telegram and slack webhooks
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest always_on_agents/06_chat_gateway_agent
```

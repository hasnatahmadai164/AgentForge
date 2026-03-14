# Toolbox Agent

An agent that builds its tool list from the shared tool catalog. The server decides which tools exist, and each request can only pick from that list. Tools that need a key you do not have are skipped instead of failing.

## What you will learn

- Giving an agent many tools without giving it every tool
- A server side allowlist as the safety layer, not the prompt
- Reading tool results as data, never as instructions

## How it works

The catalog knows what each tool needs (a key, a package, an object). The toolbox filters by the server allowlist, builds the ready ones and runs a tool loop with a step limit. Tools that can send messages, spend money or touch accounts are not in the default list and have to be enabled on purpose.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/10_toolbox_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn toolbox_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/toolbox/tools
curl -s -X POST localhost:8000/toolbox/run -H 'content-type: application/json' -d '{"message": "what is the weather in Lisbon and how many miles is 10 km?"}'
```

## Files

- `toolbox_agent.py`: allowlist, catalog loading and the tool loop
- `toolbox_agent_api.py`: tools and run routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/10_toolbox_agent
```

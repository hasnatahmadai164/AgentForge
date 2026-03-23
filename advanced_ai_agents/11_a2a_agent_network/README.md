# A2A Agent Network

Agents that find and call each other with the Agent2Agent protocol. A small server and client for the JSON-RPC binding, agent cards for discovery, tasks with states and cancellation, and an orchestrator that routes requests to remote agents.

## What you will learn

- What an agent card is and how other agents discover skills
- The task lifecycle: submitted, working, completed, failed and canceled
- Letting a model pick a remote agent without trusting it to invent one

## How it works

The server implements SendMessage, GetTask and CancelTask and builds every message with the official a2a-sdk types, so the wire format is the real one. The orchestrator reads the cards of its remote agents, asks the model which one fits, and only accepts a name it discovered. A canceled task stays canceled even if its worker finishes later.

## Run it

```bash
pip install -e "../..[a2a]"
cd advanced_ai_agents/11_a2a_agent_network
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn a2a_network_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/agents/writer/.well-known/agent-card.json
curl -s -X POST localhost:8000/orchestrate -H 'content-type: application/json' -d '{"request": "what is 12 times 12?"}'
```

## Files

- `a2a_network.py`: server, client, orchestrator and handlers
- `a2a_network_api.py`: two agents and the orchestrate route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/11_a2a_agent_network
```

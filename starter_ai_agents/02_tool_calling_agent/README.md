# Tool Calling Agent

A small agent that decides when to call tools (calculator, unit converter, word counter, clock) and returns the answer together with a trace of every tool call it made.

## What you will learn

- Building a tool loop with LangGraph instead of hiding it in a helper
- Extracting a readable trace of tool calls from the message list
- Stopping runaway loops with a step limit

## How it works

The graph has two nodes. The model node answers or asks for tools, the tool node runs them, and control goes back to the model until it stops asking. Threads are checkpointed in memory so follow up questions keep context.

## Run it

```bash
pip install -e ../..
cd starter_ai_agents/02_tool_calling_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn tool_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/agent/ask -H 'content-type: application/json' -d '{"message": "how many miles is 42 km, times 3?"}'
```

## Files

- `tool_agent.py`: tools, the agent class and trace extraction
- `tool_agent_api.py`: fastapi route that returns answer plus steps
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest starter_ai_agents/02_tool_calling_agent
```

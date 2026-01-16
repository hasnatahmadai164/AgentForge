# MCP Client Agent

A LangGraph agent that gets its tools from MCP servers instead of hardcoding them, using the LangChain MCP adapters.

## What you will learn

- Connecting an agent to MCP servers started over stdio
- How server tools become LangChain tools
- Testing an agent against a real server with a scripted model

## How it works

The client config says how to launch each server. The adapter lists the tools and wraps them as LangChain tools, which go straight into the react graph. The test runs a real server subprocess and checks the note really ends up on disk.

## Run it

```bash
pip install -e "../..[mcp]"
cd mcp_ai_agents/03_mcp_client_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn mcp_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/mcp-agent/tools
curl -s -X POST localhost:8000/mcp-agent/ask -H 'content-type: application/json' -d '{"message": "save a note called ideas saying build an agent repo"}'
```

## Files

- `mcp_agent.py`: agent class and server config helpers
- `mcp_agent_api.py`: async fastapi routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest mcp_ai_agents/03_mcp_client_agent
```

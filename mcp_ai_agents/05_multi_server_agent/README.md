# Multi Server Agent

One agent, several MCP servers, and role based tool scopes. Tool names are prefixed by server so collisions cannot happen.

## What you will learn

- Connecting to more than one MCP server
- Prefixing tool names to avoid collisions
- Least privilege: each role only sees the tools it needs

## How it works

Each server's tools are fetched separately, renamed with the server name, and filtered through fnmatch patterns defined per role. The model is only ever given the tools its role allows, so a reader cannot even ask to delete a note.

## Run it

```bash
pip install -e "../..[mcp]"
cd mcp_ai_agents/05_multi_server_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn multi_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s 'localhost:8000/multi/tools?role=reader'
curl -s 'localhost:8000/multi/tools?role=admin'
```

## Files

- `multi_agent.py`: server specs, role scopes and the agent
- `multi_agent_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest mcp_ai_agents/05_multi_server_agent
```

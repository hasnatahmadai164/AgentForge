# Secure HTTP MCP Server

Run an MCP server over streamable HTTP the way you would in production: API key auth, host header protection, stateless mode and a health check.

## What you will learn

- Streamable HTTP transport and stateless servers
- Guarding an ASGI app with a small middleware
- DNS rebinding protection and the allowed hosts list

## How it works

The MCP app is mounted inside FastAPI, wrapped in a pure ASGI middleware that checks the api key with a constant time compare. The session manager runs in the outer lifespan. Health checks stay open so load balancers keep working.

## Run it

```bash
pip install -e "../..[mcp]"
cd mcp_ai_agents/06_secure_http_mcp_server
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
AGENTFORGE_API_KEYS=s3cret uvicorn secure_server:app --port 8000
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
MCP_API_KEY=s3cret python http_client.py
```

## Files

- `secure_server.py`: server, auth middleware and app factory
- `http_client.py`: client using the http transport
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest mcp_ai_agents/06_secure_http_mcp_server
```

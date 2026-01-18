# SQLite MCP Server

Give a model safe, read only access to a database through MCP. Queries are validated, row counts are capped, and the connection itself is opened read only.

## What you will learn

- Defence in depth for database tools
- Reporting tool failures with isError instead of crashing
- Seeding a demo database for tests and demos

## How it works

Every query is checked for a single select statement and forbidden keywords, then run on a connection opened with mode=ro, so even a validator bug cannot write. Failures come back to the client as tool errors the model can read and react to.

## Run it

```bash
pip install -e "../..[mcp]"
cd mcp_ai_agents/04_sqlite_mcp_server
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
python sql_client.py
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
SQL_DB=demo.db python sql_server.py
```

## Files

- `sql_server.py`: the server, seeding and tools
- `sql_client.py`: client demo including a blocked write
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest mcp_ai_agents/04_sqlite_mcp_server
```

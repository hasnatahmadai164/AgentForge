# Your First MCP Server

A notes server built with FastMCP. It exposes four tools over stdio, stores notes in a json file, and ships with a small client that talks to it.

## What you will learn

- What an MCP server is and how a client starts it
- Writing tools with typed arguments and docstrings the model can read
- Testing a server three ways: store logic, registered tools, and a real stdio round trip

## How it works

The server process is launched by the client and speaks the protocol over stdin and stdout. Tool schemas are generated from the function signatures. The NoteStore class holds the logic and is tested without any protocol involved.

## Run it

```bash
pip install -e "../..[mcp]"
cd mcp_ai_agents/01_first_mcp_server
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
python notes_client.py
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
NOTES_FILE=notes.json python notes_server.py   # starts the server, normally a client does this for you
```

## Files

- `notes_server.py`: store plus the FastMCP server
- `notes_client.py`: a minimal client that starts the server and calls tools
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest mcp_ai_agents/01_first_mcp_server
```

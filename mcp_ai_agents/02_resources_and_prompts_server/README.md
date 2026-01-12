# Resources and Prompts Server

MCP is more than tools. This server publishes documents as resources, parameterised templates as prompts, and a search tool.

## What you will learn

- The difference between tools, resources and prompts
- Resource templates such as docs://{name}
- Blocking path traversal on names that come from a client

## How it works

Resources are read only data the application can load into context. Prompts are templates a user can pick. The library class resolves every name against the docs folder and refuses anything that escapes it.

## Run it

```bash
pip install -e "../..[mcp]"
cd mcp_ai_agents/02_resources_and_prompts_server
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
python docs_client.py
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
DOCS_DIR=../../data/sample_docs python docs_server.py
```

## Files

- `docs_server.py`: resources, prompts and a search tool
- `docs_client.py`: client that lists and reads them
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest mcp_ai_agents/02_resources_and_prompts_server
```

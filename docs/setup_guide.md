# Setup guide

## Requirements

- Python 3.10 or newer
- git
- an OpenAI key, or Ollama installed locally (you can also do everything offline with the fake provider)

## Install

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Some projects need extras. Install everything at once with:

```bash
pip install -e ".[dev,all]"
```

| Extra | Gives you | Used by |
| --- | --- | --- |
| `mcp` | the MCP sdk and langchain adapters | `mcp_ai_agents` |
| `chroma` | persistent vector store | optional in the RAG projects |
| `graph` | networkx | `rag_tutorials/08_graph_rag` |
| `schedule` | apscheduler | not required by any project, handy if you want to swap in a real scheduler |
| `search` | DuckDuckGo search | the `duckduckgo` tool |
| `finance` | yfinance | the `stocks` tool |
| `data` | pandas and duckdb | the `dataframe` and `duckdb` tools |
| `browser` | playwright (then run `playwright install chromium`) | the `browser` tool |
| `sqlite-checkpoint` | durable langgraph checkpoints through `agentforge.graph.checkpoint` | agents that must survive a restart |

## Choose a provider

Settings come from environment variables with the `AGENTFORGE_` prefix, or from a `.env` file in the folder you run from. Copy `.env.example` to start.

OpenAI:

```bash
export OPENAI_API_KEY=sk-...
```

Ollama:

```bash
ollama pull llama3.1
ollama pull nomic-embed-text
export AGENTFORGE_PROVIDER=ollama
```

Offline fake provider, handy for a classroom with no internet:

```bash
export AGENTFORGE_PROVIDER=fake
```

The fake model returns scripted or echo replies. It lets you start every API and see the shape of the responses, but the answers are not intelligent.

## Check it works

```bash
agentforge info
agentforge ask "say hello in five words"
pytest
```

## Run a project

```bash
cd rag_tutorials/01_basic_rag
uvicorn basic_rag_api:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API page that FastAPI generates.

You can also launch from the repository root:

```bash
agentforge serve rag_tutorials/01_basic_rag basic_rag_api:app
```

## Common problems

**`No module named basic_rag`**: run uvicorn from inside the project folder, or use `agentforge serve`.

**`AuthenticationError`**: the key is missing or wrong. `agentforge info` shows which provider is active.

**Connection refused on port 11434**: Ollama is not running. Start it with `ollama serve`.

**Tool calling does nothing with a small local model**: some small models ignore tool schemas. Try a larger one such as `llama3.1:8b` or `qwen2.5`.

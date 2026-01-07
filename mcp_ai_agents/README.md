# MCP AI Agents

The Model Context Protocol from both sides. You build servers that expose tools, resources and prompts, clients that let an agent use them, a multi server agent, and a server you can safely put behind HTTP with authentication.

Read 01 and 02 first to see how a server is shaped. 03 and 05 show the agent side. 06 is the one to study before exposing anything to a network.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_first_mcp_server](01_first_mcp_server/) | Your First MCP Server | Notes server with four tools over stdio |
| [02_resources_and_prompts_server](02_resources_and_prompts_server/) | Resources and Prompts Server | Resources, prompts and search over a docs folder |
| [03_mcp_client_agent](03_mcp_client_agent/) | MCP Client Agent | Agent that loads its tools from mcp servers |
| [04_sqlite_mcp_server](04_sqlite_mcp_server/) | SQLite MCP Server | Read only sql tools with validation |
| [05_multi_server_agent](05_multi_server_agent/) | Multi Server Agent | Multiple mcp servers with role scoped tools |
| [06_secure_http_mcp_server](06_secure_http_mcp_server/) | Secure HTTP MCP Server | Streamable http server with key auth and host checks |

## Working in this folder

Every project has the same layout:

```
NN_project_name/
  README.md        what it teaches and how to run it
  requirements.txt install line for that project
  <module>.py      the code
  <module>_api.py  a FastAPI app (where it makes sense)
  tests/           offline tests
```

Install the shared package once from the repository root, then run any project:

```bash
pip install -e ".[dev]"
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
cd mcp_ai_agents/01_first_mcp_server
```

Run the tests for the whole category without any key:

```bash
pytest mcp_ai_agents
```

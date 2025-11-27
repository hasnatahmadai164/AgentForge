# Starter AI Agents

Small, focused projects for people who are new to building with models. Each one introduces a single idea (memory, tools, structured output, streaming) and keeps the code short enough to read in one sitting.

Start here if you have never built an agent. Do them in order, they build on each other lightly.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_chat_with_memory](01_chat_with_memory/) | Chat With Memory | Sqlite backed chat with a sliding window |
| [02_tool_calling_agent](02_tool_calling_agent/) | Tool Calling Agent | Tool loop with a readable call trace |
| [03_structured_extraction](03_structured_extraction/) | Structured Extraction | Invoice extraction with a validation repair loop |
| [04_streaming_chat_api](04_streaming_chat_api/) | Streaming Chat API | Sse streaming with first token timing |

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
cd starter_ai_agents/01_chat_with_memory
```

Run the tests for the whole category without any key:

```bash
pytest starter_ai_agents
```

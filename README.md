# AgentForge

Hands-on projects for building agentic AI, RAG systems, MCP servers and production LLM apps in Python. Everything runs on LangChain, LangGraph and FastAPI, with OpenAI or a local Ollama model behind one switch.

Built for people who want to learn by reading and running real code, not slides. There is no UI. Every project is an API you can call with curl, plus tests you can run without a key.

## What is inside

| Folder | Projects | What you build |
| --- | --- | --- |
| [starter_ai_agents](starter_ai_agents/) | 4 | memory, tool calling, structured output, streaming |
| [rag_tutorials](rag_tutorials/) | 11 | basic, hybrid, reranked, conversational, agentic, corrective, self, graph and parent document RAG, evaluation, local models |
| [mcp_ai_agents](mcp_ai_agents/) | 6 | MCP servers, clients, a multi server agent and a secured HTTP server |
| [agent_skills](agent_skills/) | 5 + library | skill loading, routing, script running, authoring and trigger evaluation |
| [always_on_agents](always_on_agents/) | 6 | schedulers, inbox triage, webhooks, monitors, queue workers, chat gateways |
| [advanced_ai_agents](advanced_ai_agents/) | 11 | supervisors, planners, reflection, human approval, deep research, code and SQL agents, support, agent evaluation, a toolbox agent, agents that call each other over A2A |
| [advanced_llm_apps](advanced_llm_apps/) | 14 | PDF chat, memory, semantic cache, model routing, guardrails, batch jobs, prompt registry, document pipeline, dataset prep, observability with OpenTelemetry, service template, shared Redis and Postgres state, guardrail red team, voice agent |
| [agent_apps](agent_apps/) | 5 | end to end apps: research assistant, job application helper, meeting notes, data analyst, travel planner |
| [exercises](exercises/) | 10 | practice problems with tests and reference solutions: fusion, chunking, redaction, safe math, rate limits, retries, LangGraph loops, tools, JSON parsing, metrics |

All of them sit on a shared package, [`src/agentforge`](src/agentforge/), which holds the pieces you would otherwise rewrite in every project: model factory, retrieval, guardrails, tools, graph helpers, API layer and evaluation.

## Quick start

```bash
git clone <your fork or clone url>
cd agentforge
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Pick a model provider.

```bash
# OpenAI
export OPENAI_API_KEY=sk-...

# or a local model with Ollama, no key needed
ollama pull llama3.1
ollama pull nomic-embed-text
export AGENTFORGE_PROVIDER=ollama
```

Run a project.

```bash
cd rag_tutorials/01_basic_rag
uvicorn basic_rag_api:app --reload
```

Check your setup at any time with `agentforge info`, and see which agent tools work with your keys with `agentforge tools`.

## Practice

The [exercises](exercises/) folder has ten problems with tests. Start with `pytest exercises` and make the failures go away one by one. The reference solutions sit in `exercises/solutions`, look at them after you tried.

## Tests run without a key

The test suite uses a scripted fake model and hashed embeddings, so nothing calls a paid API and nothing needs the network.

```bash
pytest                      # everything
pytest rag_tutorials        # one category
pytest advanced_ai_agents/04_human_in_the_loop_agent
```

The Redis and Postgres tests use fakeredis by default. To run them against real servers, set `AGENTFORGE_TEST_REDIS_URL` and `AGENTFORGE_TEST_DATABASE_URL` (see `make test-state`).

## How the repo is organized

```
src/agentforge/     shared core package
  api/              app factory, auth, rate limiting, middleware, error handling
  llm/              provider factory and the fake models used in tests
  rag/              loaders, splitters, retrievers, rerankers, citations
  guardrails/       pii, prompt injection, moderation, output checks
  tools/            ready made agent tools: search, scraping, finance, email, browser, data, code and more
  graph/            react agent, checkpoints, streaming helpers
  memory/           history, windows, summaries
  evaluation/       datasets, metrics, runner
  state/            cache, rate limit, queue, history and vectors on memory, Redis or Postgres
<category>/NN_name/ one self contained project each
exercises/          practice problems, with solutions in exercises/solutions
docs/               guides
tests/              tests for the shared package
```

Projects import from `agentforge` and from nothing else in the repo, so you can copy a single project folder out and keep working.

## Docs

- [Setup guide](docs/setup_guide.md)
- [Learning path](docs/learning_path.md)
- [Architecture](docs/architecture.md)
- [Tool catalog](docs/tools_catalog.md)
- [Shared state backends](docs/state_backends.md)
- [Exercises](docs/exercises.md)
- [Using Ollama](docs/ollama_guide.md)
- [Testing guide](docs/testing_guide.md)
- [Deployment](docs/deployment.md)
- [Production checklist](docs/production_checklist.md)
- [Adding a project](docs/project_template.md)
- [FAQ](docs/faq.md)

## Docker

```bash
cp .env.example .env
docker compose up --build
```

The compose file starts one project API and an Ollama container. Add `--profile state` to also start Redis and a Postgres with pgvector, see [shared state backends](docs/state_backends.md). More detail is in [deployment](docs/deployment.md).

## Honest notes

- Tests prove the logic, not the quality of a real model. Run the evaluation projects against your own provider before trusting an agent.
- The code sandbox and the file tools reduce accidents. They are not a security boundary for untrusted users, use containers for that.
- Model behavior differs between providers. Small local models follow tool calling instructions less reliably than hosted ones.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues go through [SECURITY.md](SECURITY.md).

## License

MIT, see [LICENSE](LICENSE).

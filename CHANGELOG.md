# Changelog

All notable changes are listed here, newest first.

## 0.2.0

- shared state backends in `agentforge.state`: memory, Redis and Postgres implementations of the cache, rate limiter, job queue, chat history and pgvector search, selected by `AGENTFORGE_REDIS_URL` and `AGENTFORGE_DATABASE_URL`
- `create_app` uses the Redis rate limiter when Redis is configured
- new projects: scale out service, guardrail red team, voice agent, A2A agent network
- OpenTelemetry export for the observability project, with a Langfuse header helper
- new `agent_apps` category with five end to end apps
- `exercises` folder with ten problems, tests and reference solutions, checked in CI
- prompt injection detection now cleans up width tricks, look alike letters, spacing and simple encodings before matching
- `ask_structured` helper for validated model output with repair retries
- Docker compose `state` profile, CI services for Redis and Postgres

## 0.1.0

First release.

- shared core package with a provider factory for OpenAI, Ollama and a fake model for tests
- retrieval, guardrails, tools, graph helpers, memory and evaluation modules
- FastAPI layer with api key auth, rate limiting, request ids and structured errors
- starter agents, RAG tutorials, MCP agents, agent skills, always on agents, advanced agents and advanced LLM apps
- a catalog of 25+ ready made agent tools (search, scraping, knowledge, finance, email, Zoom, browser, data, code, images, everyday helpers), MCP server presets and OpenAI hosted tool settings
- Docker setup, CI workflow and contributor docs

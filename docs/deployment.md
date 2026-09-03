# Deployment

## One project in Docker

The Dockerfile builds the shared package into a wheel, installs it in a slim image and runs as a non root user. Choose the project at build time.

```bash
docker build -t agentforge \
  --build-arg PROJECT=advanced_llm_apps/11_production_agent_service \
  --build-arg APP=agent_service_api:app .

docker run --rm -p 8000:8000 --env-file .env agentforge
```

The container listens on port 8000. `/healthz` answers as long as the process is up (use it for liveness), and `/readyz` also checks that the chosen provider is configured (use it for readiness).

## Compose

```bash
cp .env.example .env
PROJECT=rag_tutorials/01_basic_rag APP=basic_rag_api:app docker compose up --build
```

This starts the api and an Ollama container. Leave `AGENTFORGE_PROVIDER=openai` to ignore the Ollama container.

For Redis and Postgres as well, add the `state` profile and point the api at them:

```bash
AGENTFORGE_REDIS_URL=redis://redis:6379/0 \
AGENTFORGE_DATABASE_URL=postgresql://postgres:postgres@postgres:5432/agentforge \
docker compose --profile state up --build
```

## Configuration

All settings are environment variables, see `.env.example`. In production:

- set `AGENTFORGE_ENVIRONMENT=prod` and `AGENTFORGE_LOG_JSON=true`
- set `AGENTFORGE_API_KEYS` to one or more long random keys
- set `AGENTFORGE_CORS_ORIGINS` to the exact origins that need browser access
- give the key through a secret manager, never bake it into the image

## Running more than one worker

Several projects keep state in process: caches, queues, rate limit counters, graph checkpoints. With more than one worker or replica those are not shared. Before scaling out:

- move chat history, queues and vectors to Postgres and caches and rate limits to Redis. This repo does that for you when `AGENTFORGE_DATABASE_URL` and `AGENTFORGE_REDIS_URL` are set, see [state backends](state_backends.md)
- LangGraph checkpoints are still per process unless you plug in a shared checkpointer
- put always on agents on a single replica, or add leader election, so work is not done twice

## Health and shutdown

Orchestrators should call `/healthz` for liveness and `/readyz` for readiness. The app handles `SIGTERM` through the server and stops background workers in the lifespan shutdown. Give the container a grace period long enough to finish in flight requests.

## Logs

With `AGENTFORGE_LOG_JSON=true` every line is a json object with the request id, so you can follow one request across log lines. The request id also comes back in the `x-request-id` response header.

# Shared state backends

One process can keep everything in memory. As soon as you run two copies behind a load balancer, or restart a copy and want to keep its data, that state has to move somewhere both copies can reach. This repo has a small layer for that in `agentforge.state`.

## What moves where

| State | In process (default) | Shared |
| --- | --- | --- |
| Answer cache | `TTLCache` | Redis (`RedisCache`) |
| Rate limit | sliding window in a dict | Redis sorted sets (`RedisRateLimiter`) |
| Job queue | `MemoryJobQueue` | Redis (`RedisJobQueue`) or Postgres (`PostgresJobQueue`) |
| Chat history | sqlite file | Postgres (`PostgresChatHistory`) |
| Vector search | `MemoryDocStore` | Postgres with pgvector (`PgVectorStore`) |

## Turning it on

Two settings decide everything.

```bash
export AGENTFORGE_REDIS_URL=redis://localhost:6379/0
export AGENTFORGE_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/agentforge
pip install -e ".[redis,postgres]"
```

Leave them empty and nothing changes, every store stays in process. `build_backends()` in `agentforge.state.factory` reads the settings and returns the matching stores, and `create_app` uses the Redis rate limiter on its own when `AGENTFORGE_REDIS_URL` is set, so every project gets a limit that is shared across replicas.

Start both services with Docker:

```bash
docker compose --profile state up -d redis postgres
```

The compose database image is `pgvector/pgvector`, which already has the extension. On your own Postgres run `create extension vector` once, or give the user enough rights to let `PgVectorStore` do it.

## Things worth understanding

**The rate limiter must be atomic.** Counting in the app and writing back later lets two replicas both see "59 requests" and both allow the 60th. The Redis limiter does the trim, add, count in one transaction and removes its own entry again when it refuses a request, so a caller who keeps retrying is not locked out longer.

**Queues need a way to give work back.** `pop` does not delete a job, it reserves it for a visibility timeout. A worker that crashes never acks, so the job comes back after the timeout. After `max_attempts` it moves to a dead list you can inspect. On Redis this is `RPOPLPUSH` into an in flight list, on Postgres it is `FOR UPDATE SKIP LOCKED` so many workers can pull from one table without waiting for each other.

**Cache keys need a version.** The scale out service puts a knowledge version in every cache key. An ingest bumps the version, so old answers become unreachable on every replica at once instead of living until they expire.

**Table names are not parameters.** SQL drivers cannot bind identifiers, so the Postgres classes check names against a strict pattern before they build a statement. Values are always bound.

## Tests

The suite runs the Redis code on fakeredis and skips the Postgres tests. To run everything on real servers:

```bash
docker compose --profile state up -d redis postgres
make test-state
```

CI starts both services and runs the same tests.

## Where to look

- `src/agentforge/state/`: the backends and the factory
- `advanced_llm_apps/12_scale_out_service`: a service built on all of them

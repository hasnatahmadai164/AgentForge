# Architecture

## Layers

```
project api        FastAPI routes, request and response models
project logic      plain classes that take a model and embeddings
shared core        agentforge: factories, rag, guardrails, tools, graph helpers
providers          OpenAI, Ollama, fake
```

Each layer only knows the one below it. Routes never build models, they ask for them through dependencies. Logic classes never read settings, they receive what they need as arguments.

## Dependency injection

Every project follows the same shape.

```python
class BasicRAG:
    def __init__(self, llm, embeddings): ...


@lru_cache
def get_rag() -> BasicRAG:
    return BasicRAG(get_llm(), get_embedder())


@router.post("/ask")
def ask(body: AskRequest, rag: BasicRAG = Depends(get_rag)): ...
```

Tests replace the dependency:

```python
app.dependency_overrides[get_rag] = lambda: BasicRAG(FakeChatModel.scripted(["..."]), HashEmbeddings())
```

That is why the suite needs no key and runs fast.

## Shared state

Cache, rate limits, job queues, chat history and vectors all sit behind small interfaces in `agentforge.state`. By default they live in the process. Set `AGENTFORGE_REDIS_URL` and `AGENTFORGE_DATABASE_URL` and the same code uses Redis and Postgres, so several replicas can serve one user. See [state backends](state_backends.md).

## Providers

`get_chat_model()` and `get_embeddings()` read settings and return a LangChain model for OpenAI or Ollama. With `AGENTFORGE_PROVIDER=fake` they return `FakeChatModel` and `HashEmbeddings`.

`FakeChatModel` supports three styles: `scripted([...])` returns replies in order, `from_rules({...})` picks a reply by a keyword in the prompt, and the default echoes the prompt. It also supports tool calls and structured output, so agent loops can be tested.

## The API layer

`create_app(title, routers)` returns a FastAPI app with:

- request id middleware and a body size limit
- structured error responses, one shape for every failure
- api key auth through `x-api-key`, off when no keys are configured
- a sliding window rate limiter per key or client address
- `/healthz` for orchestrators
- optional lifespans for background workers

## Graphs

Agents with more than one step use LangGraph. A few rules this repo follows:

- state is a `TypedDict`, and lists that grow across nodes use an `operator.add` reducer, otherwise the last write wins
- every loop has a counter and a limit in state, so it cannot run forever
- decisions are made in nodes. Conditional edge functions only read state and return a label
- do side effects after an `interrupt()`, never before it, because the node runs again on resume

## Time and randomness

Always on agents take a clock and a sleep function as arguments. Tests pass fakes, so a test that covers an hour of behavior finishes in milliseconds.

## Where state lives

| State | Where |
| --- | --- |
| chat history | sqlite through `SQLiteChatHistory` |
| vectors | memory by default, chroma when `AGENTFORGE_VECTOR_STORE=chroma` |
| graph checkpoints | memory by default, sqlite with the extra |
| caches and queues | in process, fine for one worker, use a shared store for more |

Anything held in process memory is lost on restart and not shared between workers. The READMEs say where this matters.

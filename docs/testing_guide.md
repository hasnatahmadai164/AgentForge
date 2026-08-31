# Testing guide

## Principles

- no test calls a real model or the network
- tests describe behavior, so a refactor does not break them
- every API project has at least one test through `TestClient`

## The fake model

```python
from agentforge.llm.fake import FakeChatModel, HashEmbeddings

llm = FakeChatModel.scripted(["first reply", "second reply"])
llm = FakeChatModel.from_rules({"capital": "Paris"}, default="I do not know")
```

`llm.calls` records the prompts it received, which lets you assert that something never reached the model.

For tool calling, script an `AIMessage` with `tool_calls`:

```python
from langchain_core.messages import AIMessage

call = AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "6*7"}, "id": "c1"}])
llm = FakeChatModel.scripted([call, "The answer is 42."])
```

## Fake embeddings

`HashEmbeddings` turns words into a hashed vector. Texts that share words score as similar, which is enough to test retrieval order without a model.

## Testing the API

```python
from fastapi.testclient import TestClient

app.dependency_overrides[get_rag] = lambda: rag
client = TestClient(app)
assert client.post("/rag/ask", json={"question": "hello there"}).status_code == 200
app.dependency_overrides.clear()
```

Build the object once and return it from the override. A lambda that builds a new object per request loses state between calls.

## Testing time

Pass a fake clock and a no-op sleep:

```python
async def no_sleep(_): ...


report = await run_batch(src, out, process, sleep=no_sleep)
```

## Testing graphs

- run the graph with scripted model replies and assert on the final state
- for loops, assert the step limit stops a model that never finishes
- for interrupts, start a run with a checkpointer, then resume with `Command(resume=...)`

## What tests do not prove

A passing suite shows the logic is right. It says nothing about how a real model behaves. For that, use the evaluation projects with your own dataset:

- `rag_tutorials/10_rag_evaluation`
- `advanced_ai_agents/09_agent_evaluation_harness`
- `agent_skills/05_skill_trigger_eval`

## Running

```bash
pytest                                  # everything
pytest -k hybrid                        # by name
pytest advanced_llm_apps -x             # stop at first failure
pytest agent_apps                       # the end to end apps
make exercises                          # student exercises, these fail until solved
make check-solutions                    # the same tests on the reference solutions
make test-state                         # redis and postgres tests on real servers
```

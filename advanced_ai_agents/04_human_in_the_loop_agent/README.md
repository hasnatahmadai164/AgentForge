# Human In The Loop Agent

An agent that pauses before risky tool calls (refunds, account deletion) and waits for a human to approve, reject or edit the call. Runs can be resumed hours later.

## What you will learn

- LangGraph interrupt and Command(resume=...)
- Checkpointing so a paused run survives between requests
- Why side effects must not run before an interrupt in the same node

## How it works

Safe tools run immediately. For sensitive ones the tool node asks first and the graph pauses. The API returns a run id and the pending call. A decision request resumes the graph, and a rejection is written back as a tool message so the model can explain it to the customer.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/04_human_in_the_loop_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn approval_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/runs -H 'content-type: application/json' -d '{"message": "please refund order A100"}'
curl -s -X POST localhost:8000/runs/<run_id>/decision -H 'content-type: application/json' -d '{"approve": true}'
```

## Files

- `approval_agent.py`: backend, tools and the interruptible graph
- `approval_agent_api.py`: start and decision routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/04_human_in_the_loop_agent
```

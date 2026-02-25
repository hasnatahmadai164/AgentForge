# Supervisor Multi Agent

A supervisor model routes work between specialist workers (researcher, analyst, writer) until the request is answered, with a hard step limit and a readable routing log.

## What you will learn

- The supervisor pattern in LangGraph
- Structured routing decisions and what to do with invalid ones
- Giving each worker its own tools and prompt
- Reducers for state that accumulates across steps

## How it works

The supervisor sees the transcript and the team description and returns a route as json. Each worker is a small react agent. Unknown worker names end the run, and a step cap guarantees termination even if the supervisor loops.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/01_supervisor_multi_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn supervisor_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/team/run -H 'content-type: application/json' -d '{"message": "what is 18 percent of 2450, explained simply?"}'
```

## Files

- `supervisor.py`: state, workers and the graph
- `supervisor_api.py`: run and members routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/01_supervisor_multi_agent
```

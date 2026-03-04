# Deep Research Agent

Break a question into sub questions, research them in parallel, review the notes for gaps, run another round if needed and write a cited report.

## What you will learn

- Parallel fan out with LangGraph Send
- Reducers that merge results from parallel branches
- Gap analysis between research rounds

## How it works

The planner returns sub questions and the conditional edge sends one research task per question, all running in the same step. Notes are merged with an add reducer. A review step can ask for more questions, limited by a round budget, before the writer composes the report.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/05_deep_research_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn deep_research_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/research/run -H 'content-type: application/json' -d '{"question": "give me a short history of early spaceflight"}'
```

## Files

- `deep_research.py`: planner, parallel researchers, reviewer and writer
- `deep_research_api.py`: route over the sample docs
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/05_deep_research_agent
```

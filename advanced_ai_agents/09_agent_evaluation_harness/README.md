# Agent Evaluation Harness

Test agents by what they did, not only what they said. Check which tools were called, in what order, which were forbidden and how many model calls it took.

## What you will learn

- Trajectory evaluation for tool using agents
- Ordered subsequence matching for expected tool use
- Reporting pass rate, tool recall and cost proxies

## How it works

Every message list is turned into a trajectory of tool calls and a final answer. Each case declares expected tools, forbidden tools, required answer text and a model call budget. A crashing agent counts as a failed case and the run continues.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/09_agent_evaluation_harness
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn agent_eval_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/agent-eval/run
```

## Files

- `agent_eval.py`: trajectories, checks and the runner
- `agent_eval_api.py`: route that evaluates a demo agent
- `cases.jsonl`: example cases
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/09_agent_evaluation_harness
```

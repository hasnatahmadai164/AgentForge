# Plan and Execute Agent

Plan the whole task first, execute one step at a time with tools, and let a replanner decide after every step whether to continue, change the plan or finish.

## What you will learn

- Separating planning from execution
- Replanning when a step reveals new information
- Iteration caps for long running agents

## How it works

A planner node produces a list of steps. The executor, a react agent with tools, handles the first step and records the result. The replanner reads the history and either continues, replaces the remaining steps or returns the final answer.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/02_plan_and_execute_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn plan_execute_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/plan/run -H 'content-type: application/json' -d '{"objective": "work out the cost of 12 items at 7.50 each plus 8 percent tax"}'
```

## Files

- `plan_execute.py`: planner, executor, replanner graph
- `plan_execute_api.py`: route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/02_plan_and_execute_agent
```

# Code Interpreter Agent

The model writes python to solve a task, the code runs in a restricted subprocess, and errors are fed back for repair. The final answer is based on real program output.

## What you will learn

- Letting a model compute instead of guess
- Static checks, timeouts and memory limits for generated code
- A write, run, fix loop with an attempt cap

## How it works

Code is screened with the ast module for blocked imports and calls, then run with isolated python, an empty environment and resource limits. The README is honest about limits: this reduces accidents, and untrusted users still need a container or microvm.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/06_code_interpreter_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn code_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/code/solve -H 'content-type: application/json' -d '{"task": "how many prime numbers are there below 1000?"}'
```

## Files

- `code_agent.py`: sandbox, checks and the repair graph
- `code_agent_api.py`: solve and run routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/06_code_interpreter_agent
```

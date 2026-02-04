# Skill Script Runner

Run the scripts bundled with a skill in a restricted subprocess: allowlisted names only, scrubbed environment, time and memory limits, capped output.

## What you will learn

- Why scripts beat asking a model to do arithmetic
- Sandboxing subprocesses without containers
- Exposing a script as an agent tool

## How it works

Scripts are looked up by bare file name inside the skill's scripts folder, so there is no path to manipulate. The process runs with isolated python, a minimal environment, a temp working directory and resource limits, and is killed on timeout.

## Run it

```bash
pip install -e ../..
cd agent_skills/03_skill_script_runner
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn skill_runner_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/runner/run -H 'content-type: application/json' -d '{"skill": "csv-profiler", "script": "profile_csv.py", "stdin": "a,b\n1,2\n3,4\n"}'
```

## Files

- `skill_runner.py`: the runner and the tool wrapper
- `skill_runner_api.py`: run route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_skills/03_skill_script_runner
```

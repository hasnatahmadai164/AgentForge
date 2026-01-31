# Skill Router Agent

An agent that sees only a catalog of skills, loads the matching one when a task fits, and follows its instructions.

## What you will learn

- Progressive disclosure inside a real agent loop
- Tools for loading skills and reading their reference files
- Keeping file reads confined to the skill folder

## How it works

The system prompt contains each skill's name and description. When a request matches, the model calls load_skill and receives the full instructions plus a list of bundled files. A test proves the skill body is not in the prompt before it is loaded.

## Run it

```bash
pip install -e ../..
cd agent_skills/02_skill_router_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn skill_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/skill-agent/ask -H 'content-type: application/json' -d '{"message": "write minutes from this transcript: Sam: we ship friday. Lee: I will update the docs."}'
```

## Files

- `skill_agent.py`: skill tools and the agent
- `skill_agent_api.py`: routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_skills/02_skill_router_agent
```

# Skill Authoring Toolkit

Scaffold new skills, lint them for common mistakes, and package them into a zip you can share.

## What you will learn

- What makes a skill description trigger reliably
- Linting for TODOs, dangling references and missing files
- Packaging a skill for distribution

## How it works

Scaffolding writes a valid but unfinished skill. The linter separates errors (broken references, TODO left behind) from warnings (no trigger phrase, unmentioned files). Packaging refuses to zip a skill that has errors.

## Run it

```bash
pip install -e ../..
cd agent_skills/04_skill_authoring_toolkit
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn skill_author_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/author/lint -H 'content-type: application/json' -d '{"name": "demo-skill", "skill_md": "---\nname: demo-skill\ndescription: Does demos. Use when asked for a demo.\n---\nbody"}'
```

## Files

- `skill_author.py`: scaffold, lint and package
- `skill_author_api.py`: lint route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_skills/04_skill_authoring_toolkit
```

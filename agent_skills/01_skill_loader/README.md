# Skill Loader

Parse SKILL.md files, validate them strictly and index a whole library. Only the name and description are meant to live in the prompt, everything else loads on demand.

## What you will learn

- The SKILL.md format: yaml frontmatter plus instructions
- Validating names, descriptions and folder layout
- Progressive disclosure: catalog first, full body later

## How it works

Each skill folder is parsed independently. Invalid skills are collected as errors and skipped, so one bad folder never breaks the library. The registry can print a compact catalog, search by words and expose scripts and reference files.

## Run it

```bash
pip install -e ../..
cd agent_skills/01_skill_loader
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn skill_loader_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/skills
curl -s localhost:8000/skills/meeting-notes
```

## Files

- `skill_loader.py`: parsing, validation and the registry
- `skill_loader_api.py`: list, search and read routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_skills/01_skill_loader
```

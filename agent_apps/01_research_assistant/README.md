# Research Assistant

Ask a question and get a short report with numbered sources. The model plans searches, the code runs them, and the report may only cite sources that were really found.

## What you will learn

- Planning searches with structured output and a safe fallback
- Treating web pages as untrusted data and dropping poisoned results
- Checking that every citation number points at a real source

## How it works

A plan step turns the question into a few queries. Results from any search tool are parsed back into sources, deduplicated and scanned for injection attempts before the model sees them. After writing, citation numbers outside the source list are reported.

## Run it

```bash
pip install -e "../..[search]"
cd agent_apps/01_research_assistant
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn research_assistant_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/research -H 'content-type: application/json' -d '{"question": "How do retrieval augmented generation systems reduce hallucinations?"}'
```

## Files

- `research_assistant.py`: planning, gathering, injection filtering and writing
- `research_assistant_api.py`: research route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_apps/01_research_assistant
```

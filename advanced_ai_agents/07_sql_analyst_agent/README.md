# SQL Analyst Agent

Ask questions in plain language and get answers backed by real queries. The agent reads the schema, writes SQL, runs it read only, repairs errors and explains the result.

## What you will learn

- Schema aware text to SQL
- Feeding database errors back to the model
- Read only execution and row caps for safety

## How it works

The graph loads the schema, asks for a query, validates and runs it. Errors, including refused write statements, go back into a fix prompt until the attempt limit. The answer is written from the actual rows, and the response includes the SQL for auditing.

## Run it

```bash
pip install -e ../..
cd advanced_ai_agents/07_sql_analyst_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn sql_analyst_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/analyst/ask -H 'content-type: application/json' -d '{"question": "which region sold the most units?"}'
```

## Files

- `sql_analyst.py`: demo database and the graph
- `sql_analyst_api.py`: ask and schema routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_ai_agents/07_sql_analyst_agent
```

# Data Analyst App

Upload CSV files and ask questions in plain language. The model writes SQL, a read only DuckDB runs it on in memory copies, and every answer comes with the queries behind it.

## What you will learn

- Giving a model a database without giving it your disk
- Size, row and table limits on uploads
- Returning the queries so a person can check the numbers

## How it works

Each CSV becomes a table in an in memory DuckDB with external file access switched off. Only SELECT statements pass the validator. The agent loop has a step limit and the response lists every SQL query it ran.

## Run it

```bash
pip install -e "../..[data]"
cd agent_apps/04_data_analyst_app
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn data_analyst_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X PUT localhost:8000/analyst/datasets/sales --data-binary @sales.csv
curl -s -X POST localhost:8000/analyst/ask -H 'content-type: application/json' -d '{"question": "Which region sold the most units?"}'
```

## Files

- `data_analyst.py`: dataset handling and the analyst agent
- `data_analyst_api.py`: upload, schema and ask routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_apps/04_data_analyst_app
```

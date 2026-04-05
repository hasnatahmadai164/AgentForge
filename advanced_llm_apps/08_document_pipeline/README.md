# Document Pipeline

Classify a document, extract fields with a schema for its type, check business rules and let the model repair its own mistakes. Anything unresolved is flagged for human review.

## What you will learn

- Typed extraction with pydantic schemas
- Validation errors as repair prompts
- Business rules that a schema cannot express, like totals matching line items

## How it works

A classifier returns a type and confidence. Low confidence or unknown types stop early. Extraction output is validated, then checked by business rules, and failures go back to the model with the exact problems. After a fixed number of repairs the document is marked for review.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/08_document_pipeline
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn doc_pipeline_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/docs/process -H 'content-type: application/json' -d '{"text": "Invoice INV-7 from Acme Ltd, 2 widgets at 10 EUR each, total 20 EUR"}'
```

## Files

- `doc_pipeline.py`: schemas, checks and the pipeline
- `doc_pipeline_api.py`: process, classify and schemas routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/08_document_pipeline
```

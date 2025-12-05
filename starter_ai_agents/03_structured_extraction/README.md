# Structured Extraction

Turn messy invoice text into a validated pydantic object. Includes a repair loop that feeds validation errors back to the model, and a native structured output path for comparison.

## What you will learn

- Designing pydantic schemas that catch bad model output
- Repairing invalid json with the exact validation error
- Cross checking extracted numbers instead of trusting them

## How it works

The prompt carries the json schema. The reply is parsed and validated, and on failure the validation problems are sent back to the model for another try. After success a sanity check compares the stated total to the sum of line items and reports any mismatch as an issue.

## Run it

```bash
pip install -e ../..
cd starter_ai_agents/03_structured_extraction
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn extractor_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/extract/invoice -H 'content-type: application/json' -d '{"text": "Invoice INV-7 from Acme Corp: 2 widgets at 10.50 EUR each, total 21.00"}'
```

## Files

- `extractor.py`: schemas, repair loop and sanity checks
- `extractor_api.py`: fastapi route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest starter_ai_agents/03_structured_extraction
```

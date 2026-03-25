# PDF Chat

Upload PDFs through the API and ask questions about them. Every answer cites the file and page it came from, and you can restrict a question to one document.

## What you will learn

- Handling file uploads safely (size, type, page limits, encrypted files)
- Keeping page numbers on chunks so citations stay correct
- Scoping retrieval to a single document

## How it works

Pages are extracted with pypdf and split page by page, so a chunk can never straddle two pages. Files without a text layer are rejected with a clear message instead of silently indexing nothing.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/01_pdf_chat
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn pdf_chat_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -F file=@report.pdf localhost:8000/pdf/upload
curl -s -X POST localhost:8000/pdf/ask -H 'content-type: application/json' -d '{"question": "what were the main findings?"}'
```

## Files

- `pdf_chat.py`: loading, indexing and answering
- `pdf_chat_api.py`: upload, ask, list and delete routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/01_pdf_chat
```

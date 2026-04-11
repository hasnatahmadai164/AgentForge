# LLM Observability

Tracing for llm apps. Nested spans, token usage and cost per model call, errors, and queries for slow or expensive requests, stored in sqlite.

## What you will learn

- Context variables for parent child spans
- Turning token usage into dollars with a price table
- A LangChain callback that records every model call
- Sending the same traces to Langfuse, Tempo or Jaeger with OpenTelemetry

## How it works

A tracer context manager opens spans and keeps the current one in a context variable, so a callback attached to a model call can find its parent. The price table matches by longest prefix, so a mini model is not charged at the full model rate.

## Run it

```bash
pip install -e "../..[otel]"
cd advanced_llm_apps/10_llm_observability
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn llm_observability_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/observe/ask -H 'content-type: application/json' -d '{"question": "hello"}'
curl -s localhost:8000/observe/summary
```

## Files

- `llm_observability.py`: spans, store, tracer and callback
- `otel_sink.py`: export finished traces over OpenTelemetry, also to Langfuse
- `llm_observability_api.py`: ask and trace query routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/10_llm_observability
```

# Advanced LLM Apps

The services around the model that decide whether an llm product survives production: document chat, memory, caching, routing, guardrails, batch jobs, prompt versioning, structured extraction, dataset preparation, observability with OpenTelemetry export, a service template, shared Redis and Postgres state, a guardrail red team and a voice agent.

Pick by the problem you have. 11 is a good capstone because it combines several of the others, and 12 shows what changes when you run more than one copy.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_pdf_chat](01_pdf_chat/) | PDF Chat | PDF upload and question answering with page citations |
| [02_long_term_memory_service](02_long_term_memory_service/) | Long Term Memory Service | Per user long term memory with recall and forgetting |
| [03_semantic_cache_gateway](03_semantic_cache_gateway/) | Semantic Cache Gateway | Semantic cache gateway with TTL and stats |
| [04_model_router](04_model_router/) | Model Router | Complexity routing with fallbacks and a budget |
| [05_guardrails_service](05_guardrails_service/) | Guardrails Service | Guarded chat with audit log |
| [06_batch_pipeline](06_batch_pipeline/) | Batch Pipeline | Resumable async batch processing |
| [07_prompt_registry](07_prompt_registry/) | Prompt Registry | Versioned prompts with experiments |
| [08_document_pipeline](08_document_pipeline/) | Document Pipeline | Classify, extract, validate and repair documents |
| [09_finetune_data_prep](09_finetune_data_prep/) | Fine Tune Data Prep | Chat dataset validation and splitting for fine tuning |
| [10_llm_observability](10_llm_observability/) | LLM Observability | Span tracing with cost tracking and opentelemetry export |
| [11_production_agent_service](11_production_agent_service/) | Production Agent Service | Production agent service template |
| [12_scale_out_service](12_scale_out_service/) | Scale Out Service | Knowledge service on shared redis and postgres state |
| [13_guardrail_red_team](13_guardrail_red_team/) | Guardrail Red Team | Red team pack for the input guardrails |
| [14_voice_agent](14_voice_agent/) | Voice Agent | Speech to text and text to speech agent |

## Working in this folder

Every project has the same layout:

```
NN_project_name/
  README.md        what it teaches and how to run it
  requirements.txt install line for that project
  <module>.py      the code
  <module>_api.py  a FastAPI app (where it makes sense)
  tests/           offline tests
```

Install the shared package once from the repository root, then run any project:

```bash
pip install -e ".[dev]"
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
cd advanced_llm_apps/01_pdf_chat
```

Run the tests for the whole category without any key:

```bash
pytest advanced_llm_apps
```

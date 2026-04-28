# Job Application Helper

Compare a resume with a job post, see which keywords match and which are missing, and get a cover letter that sticks to the facts in the resume.

## What you will learn

- An explainable score before any model is involved
- Redacting contact details before text leaves your machine
- Catching invented numbers in generated text and sending them back for repair

## How it works

Keyword coverage gives the match score. The model writes the letter from the redacted resume. Every number in the letter must appear in the resume or the job post, otherwise the model is asked to fix it, and anything left over is returned as unsupported.

## Run it

```bash
pip install -e ../..
cd agent_apps/02_job_application_helper
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn job_helper_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/jobs/prepare -H 'content-type: application/json' -d @application.json
```

## Files

- `job_helper.py`: keyword matching, drafting and number checks
- `job_helper_api.py`: prepare route
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest agent_apps/02_job_application_helper
```

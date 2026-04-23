# Voice Agent

Talk to an agent. Audio goes in, the OpenAI speech to text endpoint turns it into words, the agent answers, and the text to speech endpoint turns the answer back into audio.

## What you will learn

- The three stage voice pipeline and where each stage can fail
- Writing for the ear: removing markdown, links and code before speech
- Guarding what is heard, not only what is typed

## How it works

A client class wraps the transcription and speech endpoints with size, type and voice checks, and an injectable transport so tests never touch the network. The agent applies the guardrails to the transcript, keeps windowed history, and cleans the written answer into something that sounds natural when read aloud.

## Run it

```bash
pip install -e ../..
cd advanced_llm_apps/14_voice_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn voice_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/voice/turn/demo -H 'content-type: audio/wav' --data-binary @question.wav
```

## Files

- `voice_agent.py`: speech client, text cleanup and the voice agent
- `voice_agent_api.py`: turn, transcribe and speak routes
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest advanced_llm_apps/14_voice_agent
```

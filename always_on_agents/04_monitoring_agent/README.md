# Monitoring Agent

Checks your endpoints on a schedule, learns what normal latency looks like, and raises down, slow and recovered alerts with a short model written incident note.

## What you will learn

- Consecutive failure thresholds so one blip does not page anyone
- Statistical latency anomaly detection with a z score
- Alert cooldowns, and alerts that still go out when the model is down

## How it works

Probes run concurrently each tick. Healthy latencies build a rolling baseline, and outliers stay out of it. Alerts are deduplicated with a cooldown. The model only writes the note, so a model failure falls back to a plain message.

## Run it

```bash
pip install -e ../..
cd always_on_agents/04_monitoring_agent
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
MONITOR_TARGETS='site=https://example.com' uvicorn monitor_agent_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s localhost:8000/monitor/status
```

## Files

- `monitor_agent.py`: probe, statistics and the agent
- `monitor_agent_api.py`: routes and the background loop
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest always_on_agents/04_monitoring_agent
```

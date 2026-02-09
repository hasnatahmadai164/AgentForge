# Always On Agents

Agents that keep running instead of answering one request. Schedulers, inbox watchers, webhook receivers, monitors and queue workers, with the failure handling a long lived process needs.

These projects care about what happens at 3am: retries, backoff, duplicates, shutdown and not repeating work after a restart.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_scheduled_digest_agent](01_scheduled_digest_agent/) | Scheduled Digest Agent | Interval agent with backoff, jitter and overlap protection |
| [02_email_triage_agent](02_email_triage_agent/) | Email Triage Agent | Read only email triage with drafts and a seen store |
| [03_webhook_event_agent](03_webhook_event_agent/) | Webhook Event Agent | Signed webhooks processed by queue workers |
| [04_monitoring_agent](04_monitoring_agent/) | Monitoring Agent | Endpoint monitor with anomaly detection and cooldowns |
| [05_task_queue_worker](05_task_queue_worker/) | Task Queue Worker | Sqlite job queue with retries and dead letters |
| [06_chat_gateway_agent](06_chat_gateway_agent/) | Chat Gateway Agent | Multi platform chat gateway with commands and limits |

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
cd always_on_agents/01_scheduled_digest_agent
```

Run the tests for the whole category without any key:

```bash
pytest always_on_agents
```

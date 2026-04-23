# Agent Apps

Complete applications you could show to a user: a research assistant, a job application helper, a meeting notes agent, a data analyst and a travel planner. Each one combines the shared tools, guardrails and structured output into something that does a whole job.

Read one start to finish before you build your own. Look for where the code, and not the model, makes the decision: budgets, citations, owners, numbers and row limits.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_research_assistant](01_research_assistant/) | Research Assistant | Web research with cited reports |
| [02_job_application_helper](02_job_application_helper/) | Job Application Helper | Resume matching and fact checked cover letters |
| [03_meeting_notes_agent](03_meeting_notes_agent/) | Meeting Notes Agent | Meeting transcript to notes and action items |
| [04_data_analyst_app](04_data_analyst_app/) | Data Analyst App | Csv question answering with read only sql |
| [05_travel_planner](05_travel_planner/) | Travel Planner | Budget checked trip planning |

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
cd agent_apps/01_research_assistant
```

Run the tests for the whole category without any key:

```bash
pytest agent_apps
```

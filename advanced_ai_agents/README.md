# Advanced AI Agents

Multi step agents built on LangGraph: supervisors, planners, reflection loops, human approval, parallel research, code execution, SQL analysis, support triage, trajectory based evaluation, a tool box agent and agents that call each other over the A2A protocol.

You should be comfortable with the starter agents and basic RAG first. Every project has hard limits on steps and attempts, read how they are enforced.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_supervisor_multi_agent](01_supervisor_multi_agent/) | Supervisor Multi Agent | Supervisor routing between specialist workers |
| [02_plan_and_execute_agent](02_plan_and_execute_agent/) | Plan and Execute Agent | Planner, executor and replanner loop |
| [03_reflection_agent](03_reflection_agent/) | Reflection Agent | Writer and critic loop with a round budget |
| [04_human_in_the_loop_agent](04_human_in_the_loop_agent/) | Human In The Loop Agent | Pausing for human approval on sensitive tool calls |
| [05_deep_research_agent](05_deep_research_agent/) | Deep Research Agent | Parallel research with gap review and a cited report |
| [06_code_interpreter_agent](06_code_interpreter_agent/) | Code Interpreter Agent | Generated code in a restricted sandbox with repair |
| [07_sql_analyst_agent](07_sql_analyst_agent/) | SQL Analyst Agent | Text to sql with repair and read only execution |
| [08_customer_support_agent](08_customer_support_agent/) | Customer Support Agent | Support triage with knowledge base answers and escalation |
| [09_agent_evaluation_harness](09_agent_evaluation_harness/) | Agent Evaluation Harness | Trajectory based agent evaluation |
| [10_toolbox_agent](10_toolbox_agent/) | Toolbox Agent | Agent that loads its tools from the shared catalog |
| [11_a2a_agent_network](11_a2a_agent_network/) | A2A Agent Network | Agent to agent network over the a2a protocol |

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
cd advanced_ai_agents/01_supervisor_multi_agent
```

Run the tests for the whole category without any key:

```bash
pytest advanced_ai_agents
```

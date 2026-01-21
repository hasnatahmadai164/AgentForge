# Agent Skills

A skill is a folder with a `SKILL.md` file. The file starts with a short name and description, followed by instructions. The agent only sees the name and description until a task matches, and then it loads the full instructions. This keeps the prompt small even with dozens of skills installed.

This folder has:

| Folder | What it is |
| --- | --- |
| `skills_library/` | seven example skills, two of them with runnable scripts |
| `skill_template/` | a starting point for your own skill |
| `01_skill_loader` | parse, validate and index skills |
| `02_skill_router_agent` | an agent that discovers and loads skills on demand |
| `03_skill_script_runner` | run skill scripts in a restricted subprocess |
| `04_skill_authoring_toolkit` | scaffold, lint and package skills |
| `05_skill_trigger_eval` | measure whether the right skill gets picked |

Start with the loader, then the router agent.

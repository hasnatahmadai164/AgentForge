# Security

## Reporting a problem

Please do not open a public issue for a security problem. Contact the maintainer privately through the email on their GitHub profile and include steps to reproduce. You will get a reply as soon as possible.

## Scope notes for learners

This repo contains code that runs model written code, reads files, runs SQL and talks to the network. The safeguards are there to teach the ideas and to prevent accidents:

- the code interpreter agent runs generated code in a restricted subprocess, which is not a sandbox against a determined attacker
- file tools are limited to one directory and refuse path tricks
- SQL tools only run read only statements
- the HTTP MCP server checks host headers and api keys

Before exposing any project to untrusted users, run it in a container or microvm with no secrets, no extra network access and tight resource limits. See [docs/production_checklist.md](docs/production_checklist.md).

## Secrets

Never commit a `.env` file. Keys belong in environment variables or your secret manager.

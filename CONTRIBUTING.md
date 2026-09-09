# Contributing

Thanks for wanting to help. The repo is meant for learning, so clarity wins over cleverness.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,all]"
pre-commit install
```

## Before you open a pull request

```bash
ruff check .
pytest
```

Tests must pass without an API key and without the network. If your project needs a model, take the model as an argument and test it with `FakeChatModel`.

## Adding a project

Follow [docs/project_template.md](docs/project_template.md). The short version:

- one folder per project, named `NN_short_name`, inside the right category
- module names must be unique across the repo
- a `README.md`, a `requirements.txt` and a `tests/` folder
- an `_api.py` module with a FastAPI `app` when an API makes sense
- no hard coded keys, no network calls in tests

`python scripts/check_repo.py` checks the layout for you.

## Style

- Short comments, only where the reason is not obvious
- Type hints on public functions
- Errors that a user can act on, not bare exceptions
- Keep functions small enough to read in one screen

## Commits

Small commits with a clear first line in the imperative: `add reranker with score cutoff`, `fix off by one in window trimming`.

## Reporting bugs

Open an issue with the project name, what you ran, what you expected and what happened. Paste the full error.

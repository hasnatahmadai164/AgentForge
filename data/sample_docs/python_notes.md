# Python Notes

Python is a general purpose programming language known for readable syntax. It is widely used for data science, web backends and automation.

## Virtual environments
Create an isolated environment with `python -m venv .venv` and activate it before installing packages. This keeps project dependencies from clashing.

## Type hints
Type hints document what a function expects and returns. Tools such as mypy check them before the code runs, and pydantic uses them to validate data at runtime.

## Async code
The asyncio library runs many network calls at once on a single thread. An async function is defined with `async def` and awaited with `await`. Blocking calls inside async code freeze the whole loop.

## Packaging
Modern projects describe themselves in pyproject.toml. Install a project in editable mode with `pip install -e .` while developing.

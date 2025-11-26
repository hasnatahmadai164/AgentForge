"""Create a new project folder with the standard layout.

python scripts/new_project.py rag_tutorials 12 my_idea
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODULE = """from langchain_core.language_models.chat_models import BaseChatModel


class {cls}:
    def __init__(self, llm: BaseChatModel):
        self.llm = llm

    def run(self, text: str) -> str:
        return str(self.llm.invoke(text).content)
"""

API = """from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from {slug} import {cls}

router = APIRouter(prefix="/{slug}", tags=["{slug}"])


class RunIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@lru_cache
def get_service() -> {cls}:
    return {cls}(get_llm())


@router.post("/run")
def run(body: RunIn, svc: {cls} = Depends(get_service)) -> dict[str, str]:
    return {{"result": svc.run(body.text)}}


app = create_app("{title}", [router])
"""

TEST = """from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel
from {slug} import {cls}
from {slug}_api import app, get_service


def test_run():
    assert {cls}(FakeChatModel.scripted(["hello"])).run("hi") == "hello"


def test_api():
    svc = {cls}(FakeChatModel.scripted(["pong"]))
    app.dependency_overrides[get_service] = lambda: svc
    out = TestClient(app).post("/{slug}/run", json={{"text": "ping"}}).json()
    assert out == {{"result": "pong"}}
    app.dependency_overrides.clear()
"""

README = """# {title}

One or two sentences on what this project does.

## What you will learn

- the idea this project teaches

## How it works

## Run it

```bash
pip install -e ../..
cd {path}
uvicorn {slug}_api:app --reload
```

## Try it

```bash
curl -s -X POST localhost:8000/{slug}/run -H 'content-type: application/json' -d '{{"text": "hello"}}'
```

## Files

- `{slug}.py`: the logic
- `{slug}_api.py`: the FastAPI app
- `tests/`: offline tests

## Tests

```bash
pytest {path}
```
"""


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    category, number, name = argv
    if not (ROOT / category).is_dir():
        print(f"unknown category {category}")
        return 1
    if not re.fullmatch(r"\d{2}", number) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        print("number is two digits, name is lowercase letters, digits and underscores")
        return 1
    folder = ROOT / category / f"{number}_{name}"
    if folder.exists():
        print(f"{folder} already exists")
        return 1
    slug = name
    cls = "".join(part.capitalize() for part in name.split("_"))
    title = name.replace("_", " ").title()
    path = f"{category}/{folder.name}"
    (folder / "tests").mkdir(parents=True)
    (folder / f"{slug}.py").write_text(MODULE.format(cls=cls), encoding="utf-8")
    (folder / f"{slug}_api.py").write_text(API.format(slug=slug, cls=cls, title=title), encoding="utf-8")
    (folder / "tests" / f"test_{slug}.py").write_text(TEST.format(slug=slug, cls=cls), encoding="utf-8")
    (folder / "README.md").write_text(README.format(title=title, slug=slug, path=path), encoding="utf-8")
    (folder / "requirements.txt").write_text("-e ../..\n", encoding="utf-8")
    print(f"created {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

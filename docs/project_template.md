# Adding a project

The quickest way is the scaffold script.

```bash
python scripts/new_project.py rag_tutorials 12 my_idea
```

It creates `rag_tutorials/12_my_idea/` with a module, an api, a test and a README to fill in.

## Layout

```
NN_name/
  README.md
  requirements.txt
  name.py            logic, takes llm and embeddings as arguments
  name_api.py        FastAPI app, dependencies through lru_cache getters
  tests/
    test_name.py
```

## Rules

1. The module name must be unique in the whole repo. The root `conftest.py` puts every project folder on the path, so two projects with `app.py` would clash.
2. Logic classes receive their model. They never call `get_chat_model()` themselves.
3. The api module builds the object in a cached getter and exposes `app = create_app(...)`.
4. Tests use `FakeChatModel` and `HashEmbeddings`, and clear `dependency_overrides` at the end.
5. Add the project to its category README table.
6. Run `python scripts/check_repo.py` and `pytest`.

## README sections

- a short summary
- what you will learn
- how it works, including limits and trade offs
- run it and try it with real commands
- the files and what each does

## A minimal example

```python
# name.py
from langchain_core.language_models.chat_models import BaseChatModel


class Greeter:
    def __init__(self, llm: BaseChatModel):
        self.llm = llm

    def greet(self, who: str) -> str:
        return str(self.llm.invoke(f"Greet {who} in one line").content)
```

```python
# name_api.py
from functools import lru_cache

from fastapi import APIRouter, Depends

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from name import Greeter

router = APIRouter(prefix="/greet")


@lru_cache
def get_greeter() -> Greeter:
    return Greeter(get_llm())


@router.get("/{who}")
def greet(who: str, g: Greeter = Depends(get_greeter)) -> dict[str, str]:
    return {"greeting": g.greet(who)}


app = create_app("Greeter", [router])
```

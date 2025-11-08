import json
from pathlib import Path

from pydantic import BaseModel, Field


class EvalCase(BaseModel):
    id: str
    question: str
    reference: str = ""
    required: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


def load_cases(path: str | Path) -> list[EvalCase]:
    cases = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            cases.append(EvalCase.model_validate(json.loads(line)))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"bad eval case on line {line_no}: {exc}") from exc
    return cases

import tempfile
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel, Field
from skill_author import has_errors, lint

from agentforge.api import create_app

router = APIRouter(prefix="/author", tags=["skill-authoring"])


class LintRequest(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=64)
    skill_md: str = Field(min_length=10, max_length=100_000)


@router.post("/lint")
def lint_skill(body: LintRequest) -> dict:
    # lint works on a folder, so write the text into a temp one named after the skill
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / body.name
        folder.mkdir()
        (folder / "SKILL.md").write_text(body.skill_md, encoding="utf-8")
        issues = lint(folder)
    return {"ok": not has_errors(issues), "issues": [{"level": i.level, "message": i.message} for i in issues]}


app = create_app("Skill Authoring Toolkit", [router])

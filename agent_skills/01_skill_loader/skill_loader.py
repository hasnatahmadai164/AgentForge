import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from agentforge.errors import AgentForgeError
from agentforge.utils.text import words

DEFAULT_LIBRARY = Path(__file__).resolve().parents[1] / "skills_library"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)


class SkillError(AgentForgeError):
    pass


@dataclass
class Skill:
    name: str
    description: str
    body: str
    path: Path
    extra: dict = field(default_factory=dict)

    @property
    def scripts(self) -> list[Path]:
        folder = self.path / "scripts"
        return sorted(p for p in folder.glob("*") if p.is_file()) if folder.is_dir() else []

    @property
    def references(self) -> list[Path]:
        folder = self.path / "references"
        return sorted(p for p in folder.glob("*") if p.is_file()) if folder.is_dir() else []

    def summary(self) -> dict[str, object]:
        return {
            "name": self.name,
            "description": self.description,
            "scripts": [p.name for p in self.scripts],
            "references": [p.name for p in self.references],
        }


def parse_skill(folder: Path) -> Skill:
    md = folder / "SKILL.md"
    if not md.is_file():
        raise SkillError(f"{folder.name}: SKILL.md is missing")
    match = FRONTMATTER.match(md.read_text(encoding="utf-8"))
    if not match:
        raise SkillError(f"{folder.name}: SKILL.md must start with a --- frontmatter block")
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise SkillError(f"{folder.name}: bad frontmatter yaml ({exc})") from exc
    if not isinstance(meta, dict):
        raise SkillError(f"{folder.name}: frontmatter must be key value pairs")

    name = str(meta.get("name", "")).strip()
    description = str(meta.get("description", "")).strip()
    if not NAME_RE.match(name) or len(name) > 64:
        raise SkillError(f"{folder.name}: name must be lowercase words joined by hyphens, up to 64 characters")
    if name != folder.name:
        raise SkillError(f"{folder.name}: name '{name}' does not match the folder name")
    if not description:
        raise SkillError(f"{folder.name}: description is required")
    if len(description) > 1024:
        raise SkillError(f"{folder.name}: description is longer than 1024 characters")
    extra = {k: v for k, v in meta.items() if k not in {"name", "description"}}
    return Skill(name, description, match.group(2).strip(), folder, extra)


class SkillRegistry:
    def __init__(self) -> None:
        self.skills: dict[str, Skill] = {}
        self.errors: list[str] = []

    @classmethod
    def discover(cls, root: str | Path = DEFAULT_LIBRARY) -> "SkillRegistry":
        registry = cls()
        for folder in sorted(Path(root).iterdir()):
            if not folder.is_dir() or folder.name.startswith("."):
                continue
            try:
                skill = parse_skill(folder)
            except SkillError as exc:
                # one broken skill should not take the whole library down
                registry.errors.append(str(exc))
                continue
            registry.skills[skill.name] = skill
        return registry

    def names(self) -> list[str]:
        return sorted(self.skills)

    def get(self, name: str) -> Skill:
        try:
            return self.skills[name]
        except KeyError:
            raise SkillError(f"unknown skill: {name}") from None

    def catalog(self) -> str:
        """the only part of a skill that is always in the prompt"""
        return "\n".join(f"- {s.name}: {s.description}" for s in self.skills.values())

    def search(self, query: str, limit: int = 3) -> list[Skill]:
        q = set(words(query))

        def score(skill: Skill) -> int:
            return len(q & set(words(skill.name + " " + skill.description)))

        ranked = sorted(self.skills.values(), key=score, reverse=True)
        return [s for s in ranked if score(s) > 0][:limit]

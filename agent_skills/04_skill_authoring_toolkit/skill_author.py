import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "01_skill_loader"))
from skill_loader import NAME_RE, SkillError, parse_skill

TEMPLATE = """---
name: {name}
description: {description}
---

# {title}

## Steps

1. TODO describe the first step.
2. TODO describe the second step.
"""

LINK = re.compile(r"`((?:scripts|references)/[\w./-]+)`")
TRIGGER_HINTS = ("use when", "use this when", "when the user", "when you need")


@dataclass
class Issue:
    level: str  # error or warning
    message: str


def scaffold(root: str | Path, name: str, description: str) -> Path:
    if not NAME_RE.match(name) or len(name) > 64:
        raise SkillError("name must be lowercase words joined by single hyphens")
    folder = Path(root) / name
    if folder.exists():
        raise SkillError(f"{folder} already exists")
    folder.mkdir(parents=True)
    title = name.replace("-", " ").capitalize()
    (folder / "SKILL.md").write_text(TEMPLATE.format(name=name, description=description, title=title), encoding="utf-8")
    return folder


def lint(folder: str | Path) -> list[Issue]:
    folder = Path(folder)
    issues: list[Issue] = []
    try:
        skill = parse_skill(folder)
    except SkillError as exc:
        return [Issue("error", str(exc))]

    desc = skill.description.lower()
    if not any(hint in desc for hint in TRIGGER_HINTS):
        issues.append(Issue("warning", "description has no 'use when' trigger, the router may never pick this skill"))
    if len(skill.description) < 40:
        issues.append(Issue("warning", "description is very short, say what the skill does and when to use it"))
    lines = skill.body.splitlines()
    if len(lines) > 500:
        issues.append(Issue("warning", f"SKILL.md body has {len(lines)} lines, move detail into references/"))
    if "TODO" in skill.body:
        issues.append(Issue("error", "unfinished TODO markers left in SKILL.md"))
    for ref in sorted(set(LINK.findall(skill.body))):
        if not (folder / ref).exists():
            issues.append(Issue("error", f"SKILL.md mentions {ref} but the file does not exist"))
    mentioned = set(LINK.findall(skill.body))
    for extra in [*skill.scripts, *skill.references]:
        rel = f"{extra.parent.name}/{extra.name}"
        if rel not in mentioned and extra.name != ".gitkeep":
            issues.append(Issue("warning", f"{rel} exists but SKILL.md never mentions it"))
    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(i.level == "error" for i in issues)


def package(folder: str | Path, out_dir: str | Path) -> Path:
    folder = Path(folder)
    issues = lint(folder)
    if has_errors(issues):
        raise SkillError("fix lint errors first: " + "; ".join(i.message for i in issues if i.level == "error"))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{folder.name}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(folder.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                zf.write(path, path.relative_to(folder.parent))
    return target

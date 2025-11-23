"""Sanity checks for the repo layout. Run it before opening a pull request."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATEGORIES = [
    "starter_ai_agents",
    "rag_tutorials",
    "mcp_ai_agents",
    "agent_skills",
    "always_on_agents",
    "advanced_ai_agents",
    "advanced_llm_apps",
    "agent_apps",
]
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", "node_modules"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".yml", ".yaml", ".json", ".jsonl", ".cfg", ".ini", ".example", ""}
DASHES = ("—", "–")


def projects() -> list[Path]:
    found = []
    for cat in CATEGORIES:
        base = ROOT / cat
        if base.is_dir():
            found += [p for p in sorted(base.iterdir()) if p.is_dir() and p.name[:2].isdigit()]
    return found


def check_layout(errors: list[str]) -> None:
    module_names: dict[str, Path] = {}
    for proj in projects():
        rel = proj.relative_to(ROOT)
        for needed in ("README.md", "requirements.txt"):
            if not (proj / needed).exists():
                errors.append(f"{rel}: missing {needed}")
        tests = list((proj / "tests").glob("test_*.py")) if (proj / "tests").is_dir() else []
        if not tests:
            errors.append(f"{rel}: no tests")
        for py in proj.glob("*.py"):
            if py.name in module_names:
                errors.append(f"{rel}: module name {py.name} is also used in {module_names[py.name].relative_to(ROOT)}")
            module_names[py.name] = proj


def check_exercises(errors: list[str]) -> None:
    """every exercise has a readme, a stub that still needs work, tests and a finished solution"""
    base = ROOT / "exercises"
    if not base.is_dir():
        return
    for folder in sorted(p for p in base.iterdir() if p.is_dir() and p.name[:2].isdigit()):
        rel = folder.relative_to(ROOT)
        stubs = [p for p in folder.glob("ex_*.py")]
        tests = list(folder.glob("test_ex_*.py"))
        if not (folder / "README.md").exists():
            errors.append(f"{rel}: missing README.md")
        if len(stubs) != 1 or len(tests) != 1:
            errors.append(f"{rel}: needs exactly one ex_*.py stub and one test_ex_*.py")
            continue
        if "NotImplementedError" not in stubs[0].read_text(encoding="utf-8"):
            errors.append(f"{rel}: the stub has no NotImplementedError left, it looks solved")
        solution = base / "solutions" / folder.name / stubs[0].name
        if not solution.exists():
            errors.append(f"{rel}: no solution at {solution.relative_to(ROOT)}")
        elif "NotImplementedError" in solution.read_text(encoding="utf-8"):
            errors.append(f"{solution.relative_to(ROOT)}: the solution is unfinished")


def iter_text_files() -> list[Path]:
    out = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in TEXT_SUFFIXES and path.name != "check_repo.py":
            out.append(path)
    return out


def check_text(errors: list[str]) -> None:
    for path in iter_text_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), start=1):
            if any(d in line for d in DASHES):
                errors.append(f"{path.relative_to(ROOT)}:{n}: long dash character")


def main() -> int:
    errors: list[str] = []
    check_layout(errors)
    check_exercises(errors)
    check_text(errors)
    for e in errors:
        print(e)
    count = len(projects())
    exercises = len(list((ROOT / "exercises").glob("[0-9][0-9]_*")))
    print(f"{count} projects and {exercises} exercises checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

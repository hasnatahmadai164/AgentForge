import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_repo.py"


def load():
    spec = importlib.util.spec_from_file_location("check_repo", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_repo_layout_is_clean():
    mod = load()
    errors: list[str] = []
    mod.check_layout(errors)
    mod.check_exercises(errors)
    mod.check_text(errors)
    assert errors == []


def test_projects_are_found():
    assert len(load().projects()) >= 50


def test_exercises_are_found_and_checked():
    mod = load()
    assert len(list((mod.ROOT / "exercises").glob("[0-9][0-9]_*"))) >= 8


def test_a_solved_stub_is_reported(tmp_path, monkeypatch):
    mod = load()
    (tmp_path / "exercises" / "01_x").mkdir(parents=True)
    (tmp_path / "exercises" / "solutions" / "01_x").mkdir(parents=True)
    (tmp_path / "exercises" / "01_x" / "README.md").write_text("x")
    (tmp_path / "exercises" / "01_x" / "ex_x.py").write_text("def f():\n    return 1\n")
    (tmp_path / "exercises" / "01_x" / "test_ex_x.py").write_text("")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    errors: list[str] = []
    mod.check_exercises(errors)
    assert any("looks solved" in e for e in errors) and any("no solution" in e for e in errors)

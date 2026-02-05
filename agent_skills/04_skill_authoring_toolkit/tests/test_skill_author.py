import zipfile

import pytest
from fastapi.testclient import TestClient
from skill_author import has_errors, lint, package, scaffold
from skill_author_api import app
from skill_loader import DEFAULT_LIBRARY, SkillError


def messages(issues):
    return [i.message for i in issues]


def test_scaffold_creates_a_loadable_but_unfinished_skill(tmp_path):
    folder = scaffold(tmp_path, "release-notes", "Write release notes. Use when the user lists merged changes.")
    issues = lint(folder)
    assert has_errors(issues) and any("TODO" in m for m in messages(issues))


def test_scaffold_rejects_bad_names_and_duplicates(tmp_path):
    with pytest.raises(SkillError):
        scaffold(tmp_path, "Bad Name", "x")
    scaffold(tmp_path, "good-name", "desc")
    with pytest.raises(SkillError, match="exists"):
        scaffold(tmp_path, "good-name", "desc")


def test_bundled_skills_have_no_lint_errors():
    for folder in sorted(p for p in DEFAULT_LIBRARY.iterdir() if p.is_dir()):
        assert not has_errors(lint(folder)), (folder.name, messages(lint(folder)))


def test_missing_trigger_and_dangling_reference(tmp_path):
    folder = tmp_path / "odd-skill"
    folder.mkdir()
    (folder / "SKILL.md").write_text(
        "---\nname: odd-skill\ndescription: Short.\n---\nSee `references/gone.md` for more.\n", encoding="utf-8"
    )
    msgs = messages(lint(folder))
    assert any("use when" in m for m in msgs)
    assert any("references/gone.md" in m and "does not exist" in m for m in msgs)


def test_unmentioned_script_is_a_warning(tmp_path):
    folder = scaffold(tmp_path, "tool-skill", "Does a thing with a script. Use when the user wants the thing done.")
    (folder / "SKILL.md").write_text(
        "---\nname: tool-skill\ndescription: Does a thing with a script. Use when the user wants the thing done.\n---\nbody\n",
        encoding="utf-8",
    )
    (folder / "scripts").mkdir()
    (folder / "scripts" / "go.py").write_text("print(1)\n", encoding="utf-8")
    issues = lint(folder)
    assert not has_errors(issues) and any("scripts/go.py" in i.message for i in issues)


def test_package_refuses_broken_and_zips_good(tmp_path):
    bad = scaffold(tmp_path, "bad-one", "desc")
    with pytest.raises(SkillError):
        package(bad, tmp_path / "out")
    good = DEFAULT_LIBRARY / "csv-profiler"
    zip_path = package(good, tmp_path / "out")
    names = zipfile.ZipFile(zip_path).namelist()
    assert "csv-profiler/SKILL.md" in names and "csv-profiler/scripts/profile_csv.py" in names


def test_api_lint():
    client = TestClient(app)
    ok = client.post(
        "/author/lint",
        json={
            "name": "demo-skill",
            "skill_md": "---\nname: demo-skill\ndescription: Does demos in detail. Use when someone asks for a demo.\n---\nbody",
        },
    )
    assert ok.json()["ok"] is True
    bad = client.post("/author/lint", json={"name": "demo-skill", "skill_md": "no frontmatter at all"})
    assert bad.json()["ok"] is False
    assert client.post("/author/lint", json={"name": "Bad Name", "skill_md": "x" * 20}).status_code == 422

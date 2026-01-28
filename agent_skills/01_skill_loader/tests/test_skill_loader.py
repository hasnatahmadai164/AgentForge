import pytest
from fastapi.testclient import TestClient
from skill_loader import DEFAULT_LIBRARY, SkillError, SkillRegistry, parse_skill
from skill_loader_api import app, get_registry


def write_skill(root, folder, text):
    d = root / folder
    d.mkdir()
    (d / "SKILL.md").write_text(text, encoding="utf-8")
    return d


GOOD = "---\nname: demo-skill\ndescription: Does a demo. Use when testing.\n---\n# Body\nstep one\n"


def test_parses_valid_skill(tmp_path):
    skill = parse_skill(write_skill(tmp_path, "demo-skill", GOOD))
    assert skill.name == "demo-skill" and skill.body.startswith("# Body")


@pytest.mark.parametrize(
    "text, message",
    [
        ("no frontmatter here", "frontmatter"),
        ("---\nname: demo-skill\n---\nbody", "description is required"),
        ("---\nname: Demo_Skill\ndescription: x\n---\n", "lowercase"),
        ("---\nname: other-name\ndescription: x\n---\n", "does not match"),
        ("---\nname: demo-skill\ndescription: " + "x" * 1100 + "\n---\n", "1024"),
        ("---\n: : :\n---\n", "yaml"),
    ],
)
def test_rejects_invalid_skills(tmp_path, text, message):
    folder = write_skill(tmp_path, "demo-skill", text)
    with pytest.raises(SkillError, match=message):
        parse_skill(folder)


def test_missing_skill_md(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(SkillError, match="missing"):
        parse_skill(tmp_path / "empty")


def test_discover_collects_errors_without_failing(tmp_path):
    write_skill(tmp_path, "demo-skill", GOOD)
    write_skill(tmp_path, "broken", "oops")
    reg = SkillRegistry.discover(tmp_path)
    assert reg.names() == ["demo-skill"] and len(reg.errors) == 1


def test_bundled_library_loads_cleanly():
    reg = SkillRegistry.discover(DEFAULT_LIBRARY)
    assert reg.errors == []
    assert {"meeting-notes", "code-review", "csv-profiler"} <= set(reg.names())
    assert [p.name for p in reg.get("csv-profiler").scripts] == ["profile_csv.py"]
    assert [p.name for p in reg.get("code-review").references] == ["checklist.md"]


def test_catalog_has_descriptions_but_not_bodies():
    reg = SkillRegistry.discover(DEFAULT_LIBRARY)
    catalog = reg.catalog()
    assert "meeting-notes:" in catalog
    assert "Read the whole transcript" not in catalog


def test_search_finds_relevant_skill():
    reg = SkillRegistry.discover(DEFAULT_LIBRARY)
    assert reg.search("please review this pull request diff")[0].name == "code-review"


def test_api():
    app.dependency_overrides[get_registry] = lambda: SkillRegistry.discover(DEFAULT_LIBRARY)
    client = TestClient(app)
    assert len(client.get("/skills").json()["skills"]) >= 7
    assert "Read the whole transcript" in client.get("/skills/meeting-notes").json()["body"]
    assert client.get("/skills/nope").status_code == 404
    app.dependency_overrides.clear()

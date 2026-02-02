import json

import pytest
from fastapi.testclient import TestClient
from skill_loader import DEFAULT_LIBRARY, SkillRegistry
from skill_runner import ScriptRunner, make_script_tool
from skill_runner_api import app, get_runner

from agentforge.errors import ToolExecutionError

CSV = "name,age,city\nann,30,rome\nbo,40,\ncy,,paris\n"


def runner(timeout=10.0):
    return ScriptRunner(SkillRegistry.discover(DEFAULT_LIBRARY), timeout=timeout)


def test_csv_profiler_runs_and_reports():
    result = runner().run("csv-profiler", "profile_csv.py", stdin=CSV)
    assert result.ok
    report = json.loads(result.stdout)
    assert report["rows"] == 3
    assert report["columns"]["age"] == {"missing": 1, "unique": 2, "min": 30.0, "max": 40.0, "mean": 35.0}
    assert report["columns"]["city"]["missing"] == 1


def test_json_validator_reports_error_position():
    result = runner().run("json-validator", "validate_json.py", stdin='{"a": 1,}')
    out = json.loads(result.stdout)
    assert out["valid"] is False and out["line"] == 1


@pytest.mark.parametrize("script", ["../../SKILL.md", "/bin/sh", "nope.py", "validate_json.py/../x"])
def test_only_listed_scripts_can_run(script):
    with pytest.raises(ToolExecutionError):
        runner().resolve("json-validator", script)


def test_script_from_another_skill_is_not_reachable():
    with pytest.raises(ToolExecutionError):
        runner().resolve("csv-profiler", "validate_json.py")


def test_timeout_is_enforced(tmp_path):
    skill = tmp_path / "slow-skill"
    (skill / "scripts").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: slow-skill\ndescription: sleeps\n---\nbody", encoding="utf-8")
    (skill / "scripts" / "nap.py").write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    slow = ScriptRunner(SkillRegistry.discover(tmp_path), timeout=0.5)
    result = slow.run("slow-skill", "nap.py")
    assert result.timed_out and not result.ok


def test_environment_is_scrubbed(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPER_SECRET", "hunter2")
    skill = tmp_path / "env-skill"
    (skill / "scripts").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: env-skill\ndescription: prints env\n---\nbody", encoding="utf-8")
    (skill / "scripts" / "show.py").write_text(
        "import os\nprint(os.environ.get('SUPER_SECRET', 'hidden'))\n", encoding="utf-8"
    )
    result = ScriptRunner(SkillRegistry.discover(tmp_path)).run("env-skill", "show.py")
    assert result.stdout.strip() == "hidden"


def test_tool_wrapper_returns_text_or_error():
    tool = make_script_tool(runner())
    assert '"valid": true' in tool.invoke({"skill": "json-validator", "script": "validate_json.py", "stdin": "[1, 2]"})
    assert tool.invoke({"skill": "json-validator", "script": "evil.py"}).startswith("error")


def test_api():
    app.dependency_overrides[get_runner] = runner
    client = TestClient(app)
    ok = client.post("/runner/run", json={"skill": "csv-profiler", "script": "profile_csv.py", "stdin": CSV}).json()
    assert ok["ok"] and json.loads(ok["stdout"])["rows"] == 3
    assert client.post("/runner/run", json={"skill": "ghost", "script": "x.py"}).status_code == 404
    app.dependency_overrides.clear()

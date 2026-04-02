import pytest
from fastapi.testclient import TestClient
from prompt_registry import PromptError, PromptRegistry
from prompt_registry_api import app, get_registry


def reg():
    r = PromptRegistry()
    r.publish("greeter", "Hello {{ name }}, welcome to {{place}}.")
    return r


def test_versions_increment_and_latest_is_active():
    r = reg()
    r.publish("greeter", "Hi {{name}}!", note="shorter")
    assert [v.version for v in r.history("greeter")] == [1, 2]
    assert r.get("greeter").template == "Hi {{name}}!"


def test_render_checks_variables():
    r = reg()
    v = r.get("greeter")
    assert v.variables == ["name", "place"]
    assert v.render(name="Sam", place="Oslo") == "Hello Sam, welcome to Oslo."
    with pytest.raises(PromptError, match="place"):
        v.render(name="Sam")


def test_unpublished_draft_stays_inactive_until_rollback():
    r = reg()
    r.publish("greeter", "draft {{name}}", activate=False)
    assert r.get("greeter").version == 1
    assert r.rollback("greeter", 2).version == 2
    assert r.get("greeter").version == 2
    with pytest.raises(PromptError):
        r.rollback("greeter", 9)


@pytest.mark.parametrize("name", ["Bad Name", "x", "has/slash", ""])
def test_bad_names(name):
    with pytest.raises(PromptError):
        PromptRegistry().publish(name, "text")


def test_empty_template_rejected():
    with pytest.raises(PromptError):
        PromptRegistry().publish("ok-name", "   ")


def test_assignment_is_sticky_and_roughly_even():
    r = reg()
    r.publish("greeter", "Hi {{name}}")
    r.start_experiment("greeter", 1, 2, split_b=0.5)
    first = r.assign("greeter", "user-1").version
    assert all(r.assign("greeter", "user-1").version == first for _ in range(5))
    arms = [r.assign("greeter", f"u{i}").version for i in range(400)]
    assert 140 < arms.count(2) < 260


def test_split_extremes_and_stop():
    r = reg()
    r.publish("greeter", "Hi {{name}}")
    r.start_experiment("greeter", 1, 2, split_b=0.999)
    assert sum(r.assign("greeter", f"u{i}").version == 2 for i in range(50)) >= 48
    r.stop_experiment("greeter")
    assert r.assign("greeter", "u1").version == 2  # back to the active version
    with pytest.raises(PromptError):
        r.start_experiment("greeter", 1, 2, split_b=1.0)
    with pytest.raises(PromptError):
        r.start_experiment("greeter", 1, 7)


def test_outcomes():
    r = reg()
    for ok in (True, True, False):
        r.record("greeter", 1, ok)
    assert r.results("greeter") == {1: {"n": 3, "successes": 2, "rate": 0.667}}


def test_api():
    r = PromptRegistry()
    app.dependency_overrides[get_registry] = lambda: r
    client = TestClient(app)
    assert client.put("/prompts/summarize", json={"template": "Summarize {{text}}"}).json()["version"] == 1
    assert client.put("/prompts/summarize", json={"template": "TL;DR {{text}}", "note": "v2"}).json()["version"] == 2
    assert client.put("/prompts/Bad", json={"template": "x"}).status_code == 422
    out = client.post("/prompts/summarize/render", json={"variables": {"text": "abc"}}).json()
    assert out == {"version": 2, "text": "TL;DR abc"}
    assert client.post("/prompts/summarize/render", json={}).status_code == 422
    assert client.post("/prompts/ghost/render", json={}).status_code == 404
    assert client.post("/prompts/summarize/rollback/1").json() == {"active": 1}
    assert client.post("/prompts/summarize/experiment", json={"version_a": 1, "version_b": 2}).status_code == 200
    arm = client.post("/prompts/summarize/render", json={"variables": {"text": "x"}, "user_key": "kim"}).json()[
        "version"
    ]
    client.post("/prompts/summarize/outcome", json={"version": arm, "success": True})
    assert client.get("/prompts/summarize/results").json()[str(arm)]["n"] == 1
    assert len(client.get("/prompts/summarize/history").json()) == 2
    assert client.get("/prompts").json() == ["summarize"]
    app.dependency_overrides.clear()

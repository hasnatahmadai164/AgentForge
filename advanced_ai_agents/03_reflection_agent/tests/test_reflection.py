import json

from fastapi.testclient import TestClient
from reflection import ReflectionAgent
from reflection_api import app, get_llm_cached

from agentforge.llm.fake import FakeChatModel


def models(scores, drafts=("draft v1", "draft v2", "draft v3", "draft v4")):
    drafts_q, scores_q = list(drafts), list(scores)

    def writer(messages):
        return drafts_q.pop(0)

    def critic(messages):
        score = scores_q.pop(0)
        return json.dumps({"score": score, "issues": [f"fix {score}"] if score < 8 else []})

    return FakeChatModel(responder=writer), FakeChatModel(responder=critic)


def test_accepts_first_draft_when_good_enough():
    writer, critic = models([9])
    out = ReflectionAgent(writer, critic).run("write a haiku about rain")
    assert out["rounds"] == 1 and out["accepted"] and out["draft"] == "draft v1"


def test_revises_until_threshold():
    writer, critic = models([4, 6, 9])
    out = ReflectionAgent(writer, critic).run("write a haiku about rain")
    assert out["rounds"] == 3 and out["draft"] == "draft v3"
    assert [h["score"] for h in out["history"]] == [4, 6, 9]


def test_revision_prompt_carries_the_critique():
    writer, critic = models([3, 9])
    ReflectionAgent(writer, critic).run("write a haiku about rain")
    revise_prompt = str(writer.calls[1][-1].content)
    assert "fix 3" in revise_prompt and "draft v1" in revise_prompt


def test_round_budget_stops_endless_polishing():
    writer, critic = models([2, 3, 4, 5])
    out = ReflectionAgent(writer, critic, max_rounds=3).run("write a haiku about rain")
    assert out["rounds"] == 3 and not out["accepted"]


def test_api():
    writer, critic = models([9])
    llm = FakeChatModel(
        responder=lambda m: json.dumps({"score": 9, "issues": []}) if "[critique]" in str(m[-1].content) else "a poem"
    )
    app.dependency_overrides[get_llm_cached] = lambda: llm
    out = TestClient(app).post("/reflect/run", json={"task": "write a haiku about rain"}).json()
    assert out["accepted"] and out["draft"] == "a poem"
    app.dependency_overrides.clear()

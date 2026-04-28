import json

from fastapi.testclient import TestClient
from job_helper import JobHelper, keywords, match, numbers_in
from job_helper_api import app, get_helper

from agentforge.llm.fake import FakeChatModel

RESUME = """Sam Lee, sam.lee@example.com, 415-555-0134
Backend engineer. Built Python services with FastAPI and PostgreSQL, cut p95 latency by 40%.
Led a team of 4. Wrote CI pipelines with GitHub Actions and Docker."""
JOB = """We are hiring a backend engineer. You will build Python services with FastAPI, Kubernetes and Terraform.
Requirements: Python, PostgreSQL, Docker, Kubernetes. Python experience is a must."""

LETTER = "Dear team, I build Python services with FastAPI and PostgreSQL and led a team of 4 engineers. I would like to join you. Sincerely, [Your name]"


def reply(letter=LETTER):
    return json.dumps({"summary": "A backend engineer.", "cover_letter": letter, "talking_points": ["FastAPI"]})


def test_keywords_prefers_repeated_meaningful_words():
    kw = keywords(JOB)
    assert kw[0] == "python" and "kubernetes" in kw and "the" not in kw and "will" not in kw


def test_keywords_keep_tech_names_together():
    kw = keywords("We use Node.js and C++ and C# daily. Node.js is core.")
    assert "node.js" in kw and "c++" in kw


def test_match_lists_what_is_missing():
    m = match(RESUME, JOB)
    assert "python" in m.matched and "docker" in m.matched
    assert "kubernetes" in m.missing and "terraform" in m.missing
    assert 0 < m.score < 1


def test_match_with_empty_job_is_zero():
    assert match(RESUME, "").score == 0.0


def test_numbers_in():
    assert numbers_in("cut latency by 40%, team of 4, 1,200 users.") == {"40%", "4", "1,200"}


def test_prepare_builds_a_draft_and_hides_contact_details_from_the_model():
    llm = FakeChatModel.scripted([reply()])
    out = JobHelper(llm).prepare(RESUME, JOB)
    assert out.draft.cover_letter.startswith("Dear team") and out.unsupported_numbers == []
    sent = str(llm.calls[0])
    assert "sam.lee@example.com" not in sent and "415-555-0134" not in sent
    assert "FastAPI" in sent


def test_redaction_can_be_turned_off():
    llm = FakeChatModel.scripted([reply()])
    JobHelper(llm, redact_contact=False).prepare(RESUME, JOB)
    assert "sam.lee@example.com" in str(llm.calls[0])


def test_invented_numbers_are_sent_back_and_fixed():
    bad = LETTER.replace("a team of 4", "a team of 40 and saved $2 million")
    llm = FakeChatModel.scripted([reply(bad), reply()])
    out = JobHelper(llm).prepare(RESUME, JOB)
    assert out.unsupported_numbers == [] and len(llm.calls) == 2
    assert "not in the resume" in str(llm.calls[1][-1].content)


def test_numbers_that_stay_invented_are_flagged_not_hidden():
    bad = reply(LETTER.replace("team of 4", "team of 99"))
    llm = FakeChatModel.scripted([bad])
    out = JobHelper(llm).prepare(RESUME, JOB)
    assert out.unsupported_numbers == ["99"]


def test_api():
    llm = FakeChatModel.scripted([reply()])
    app.dependency_overrides[get_helper] = lambda: JobHelper(llm)
    client = TestClient(app)
    body = client.post("/jobs/prepare", json={"resume": RESUME, "job_post": JOB}).json()
    assert "kubernetes" in body["missing"] and body["cover_letter"].startswith("Dear team")
    assert client.post("/jobs/prepare", json={"resume": "short", "job_post": JOB}).status_code == 422
    app.dependency_overrides.clear()

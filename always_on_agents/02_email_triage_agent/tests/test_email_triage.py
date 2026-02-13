import json
from email.message import EmailMessage

from email_triage import EmailTriageAgent, Mail, SeenStore, parse_message
from email_triage_api import app, get_agent
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel


class FakeMailbox:
    def __init__(self, mails):
        self.mails = mails

    def fetch_unseen(self, limit):
        return self.mails[:limit]


def reply(category, **extra):
    return json.dumps({"category": category, "summary": f"{category} mail", **extra})


MAILS = [
    Mail("1", "boss@corp.com", "server down", "prod is down, call me on 555-123-4567"),
    Mail("2", "news@letters.io", "Weekly digest", "ten links you will love"),
    Mail("3", "pal@home.org", "lunch?", "free thursday?"),
]


def test_results_are_sorted_by_priority():
    llm = FakeChatModel.scripted(
        [reply("urgent"), reply("newsletter"), reply("action", reply_needed=True, draft_reply="Thursday works")]
    )
    results = EmailTriageAgent(llm, FakeMailbox(MAILS)).process()
    assert [r.triage.category for r in results] == ["urgent", "action", "newsletter"]
    assert results[1].triage.draft_reply == "Thursday works"


def test_already_seen_mail_is_skipped():
    store = SeenStore()
    llm = FakeChatModel.scripted([reply("fyi")])
    agent = EmailTriageAgent(llm, FakeMailbox(MAILS), store)
    assert len(agent.process()) == 3
    assert agent.process() == []
    assert len(llm.calls) == 3


def test_phone_numbers_never_reach_the_model():
    llm = FakeChatModel.scripted([reply("urgent")])
    EmailTriageAgent(llm, FakeMailbox(MAILS[:1])).process()
    prompt = str(llm.calls[0][-1].content)
    assert "555-123-4567" not in prompt and "[PHONE]" in prompt


def test_unparseable_model_output_falls_back_to_human_review():
    llm = FakeChatModel.scripted(["I think this is urgent!"])
    result = EmailTriageAgent(llm, FakeMailbox(MAILS[:1])).process()[0]
    assert result.triage.category == "action" and "could not classify" in result.triage.summary
    assert len(llm.calls) == 2  # one retry before giving up


def test_parse_message_handles_multipart_and_encoded_subject():
    msg = EmailMessage()
    msg["From"] = "a@b.c"
    msg["Subject"] = "=?utf-8?q?Caf=C3=A9_menu?="
    msg.set_content("plain body")
    msg.add_alternative("<p>html body</p>", subtype="html")
    mail = parse_message("9", msg.as_bytes())
    assert mail.subject == "Café menu" and mail.body == "plain body"


def test_api():
    agent = EmailTriageAgent(FakeChatModel.scripted([reply("fyi")]), FakeMailbox(MAILS[:1]))
    app.dependency_overrides[get_agent] = lambda: agent
    body = TestClient(app).post("/triage/run").json()
    assert body[0]["category"] == "fyi" and body[0]["subject"] == "server down"
    app.dependency_overrides.clear()

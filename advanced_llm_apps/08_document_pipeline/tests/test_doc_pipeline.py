import json
from datetime import date, timedelta

from doc_pipeline import DocPipeline
from doc_pipeline_api import app, get_pipeline
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel

INVOICE = {
    "vendor": "Acme Ltd",
    "invoice_number": "INV-7",
    "issue_date": (date.today() - timedelta(days=30)).isoformat(),
    "currency": "EUR",
    "items": [{"description": "widget", "quantity": 2, "unit_price": 10.0}],
    "total": 20.0,
}


def cls(kind, conf=0.95):
    return json.dumps({"type": kind, "confidence": conf})


def pipe(replies, **kw):
    return DocPipeline(FakeChatModel.scripted(replies), **kw)


def test_clean_invoice():
    out = pipe([cls("invoice"), json.dumps(INVOICE)]).process("Invoice INV-7 from Acme")
    assert out.data["vendor"] == "Acme Ltd" and out.repairs == 0 and not out.needs_review


def test_repair_fixes_a_wrong_total():
    bad = {**INVOICE, "total": 99.0}
    out = pipe([cls("invoice"), json.dumps(bad), json.dumps(INVOICE)]).process("Invoice")
    assert out.repairs == 1 and out.data["total"] == 20.0


def test_schema_problem_then_repair():
    broken = {k: v for k, v in INVOICE.items() if k != "currency"}
    out = pipe([cls("invoice"), json.dumps(broken), json.dumps(INVOICE)]).process("Invoice")
    assert out.repairs == 1 and out.data["currency"] == "EUR"


def test_gives_up_after_budget_and_flags_review():
    bad = json.dumps({**INVOICE, "total": 1.0})
    out = pipe([cls("invoice"), bad], max_repairs=2).process("Invoice")
    assert out.needs_review and out.data is None and out.repairs == 2
    assert "does not match" in out.problems[0]


def test_not_json_is_handled():
    out = pipe([cls("invoice"), "sorry I cannot do that"], max_repairs=0).process("Invoice")
    assert out.needs_review and "not valid json" in out.problems[0]


def test_unknown_and_low_confidence_skip_extraction():
    llm = FakeChatModel.scripted([cls("unknown")])
    out = DocPipeline(llm).process("random words")
    assert out.needs_review and len(llm.calls) == 1
    assert pipe([cls("resume", 0.2)]).process("cv").needs_review


def test_garbage_classifier_output():
    assert pipe(["whatever"]).classify("text") == ("unknown", 0.0)
    assert pipe([cls("spaceship")]).classify("text")[0] == "unknown"


def test_empty_document():
    assert pipe(["x"]).process("   ").needs_review


def test_support_email_and_resume():
    mail = {"customer": "Lee", "topic": "billing", "urgency": "high", "summary": "double charged"}
    assert pipe([cls("support_email"), json.dumps(mail)]).process("hi...").data["topic"] == "billing"
    cv = {"name": "Ada", "skills": ["python"], "years_experience": 80}
    out = pipe([cls("resume"), json.dumps(cv)], max_repairs=0).process("cv")
    assert out.needs_review and "years_experience" in out.problems[0]


def test_api():
    p = pipe([cls("invoice"), json.dumps(INVOICE), cls("invoice")])
    app.dependency_overrides[get_pipeline] = lambda: p
    client = TestClient(app)
    assert client.post("/docs/process", json={"text": "Invoice INV-7"}).json()["data"]["invoice_number"] == "INV-7"
    assert client.post("/docs/classify", json={"text": "Invoice"}).json()["type"] == "invoice"
    assert "invoice" in client.get("/docs/schemas").json()
    assert client.post("/docs/process", json={"text": ""}).status_code == 422
    app.dependency_overrides.clear()

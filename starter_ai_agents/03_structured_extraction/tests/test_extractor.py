import json

from extractor import Extractor, Invoice
from extractor_api import app, get_extractor
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel

GOOD = {
    "vendor": "Acme Corp",
    "invoice_number": "INV-7",
    "currency": "EUR",
    "items": [{"description": "widget", "quantity": 2, "unit_price": 10.5}],
    "total": 21.0,
}
TEXT = "Invoice INV-7 from Acme Corp: 2 widgets at 10.50 EUR each, total 21.00"


def test_clean_extraction_first_try():
    result = Extractor(FakeChatModel.scripted([json.dumps(GOOD)])).extract(TEXT)
    assert result.attempts == 1 and result.issues == []
    assert result.invoice.vendor == "Acme Corp"


def test_repair_loop_fixes_bad_output():
    bad = json.dumps({**GOOD, "items": [{"description": "widget", "quantity": 0, "unit_price": 1}]})
    llm = FakeChatModel.scripted([bad, json.dumps(GOOD)])
    result = Extractor(llm).extract(TEXT)
    assert result.attempts == 2 and result.invoice is not None
    # the repair prompt must carry the validation problem back to the model
    assert "quantity" in str(llm.calls[1][-1].content)


def test_gives_up_after_max_attempts():
    result = Extractor(FakeChatModel.scripted(["not json at all"]), max_attempts=2).extract(TEXT)
    assert result.invoice is None and result.attempts == 2
    assert result.issues[0].startswith("gave up")


def test_total_mismatch_is_reported_not_fatal():
    off = json.dumps({**GOOD, "total": 99})
    result = Extractor(FakeChatModel.scripted([off])).extract(TEXT)
    assert result.invoice is not None
    assert "does not match" in result.issues[0]


def test_native_structured_output_path():
    inv = Extractor(FakeChatModel.scripted([json.dumps(GOOD)])).extract_structured(TEXT)
    assert isinstance(inv, Invoice) and inv.computed_total == 21.0


def test_api():
    ex = Extractor(FakeChatModel.scripted([json.dumps(GOOD)]))
    app.dependency_overrides[get_extractor] = lambda: ex
    res = TestClient(app).post("/extract/invoice", json={"text": TEXT})
    assert res.status_code == 200 and res.json()["invoice"]["items"][0]["quantity"] == 2
    assert TestClient(app).post("/extract/invoice", json={"text": "short"}).status_code == 422
    app.dependency_overrides.clear()

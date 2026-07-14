import pytest
from ex_pii_redactor import redact


def test_email():
    assert redact("write to sam.lee+work@example.co.uk today") == ("write to [EMAIL] today", ["email"])


@pytest.mark.parametrize("phone", ["415-555-0134", "(415) 555-0134", "+1 415 555 0134", "415.555.0134", "4155550134"])
def test_phone_formats(phone):
    text, kinds = redact(f"call {phone} now")
    assert text == "call [PHONE] now" and kinds == ["phone"]


def test_both_kinds_are_reported_sorted():
    text, kinds = redact("mail a@b.io or call 415-555-0134")
    assert text == "mail [EMAIL] or call [PHONE]" and kinds == ["email", "phone"]


def test_clean_text_is_untouched():
    assert redact("Last week we sold 1500 units at 12.50 each.") == ("Last week we sold 1500 units at 12.50 each.", [])


def test_several_matches():
    text, _ = redact("a@b.io, c@d.io")
    assert text == "[EMAIL], [EMAIL]"

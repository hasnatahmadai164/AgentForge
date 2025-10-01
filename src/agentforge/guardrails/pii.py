import re
from dataclasses import dataclass

_patterns = {
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone": re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "api_key": re.compile(r"\b(?:sk|pk)-[A-Za-z0-9_-]{16,}\b"),
    "ipv4": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
}
_card = re.compile(r"\b(?:\d[ -]?){13,19}\b")


@dataclass
class PIIFinding:
    kind: str
    value: str


def _luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def redact_pii(text: str) -> tuple[str, list[PIIFinding]]:
    findings: list[PIIFinding] = []

    def card_sub(m: re.Match[str]) -> str:
        if _luhn_ok(m.group(0)):
            findings.append(PIIFinding("credit_card", m.group(0)))
            return "[CREDIT_CARD]"
        return m.group(0)

    text = _card.sub(card_sub, text)
    for kind, pattern in _patterns.items():

        def sub(m: re.Match[str], kind: str = kind) -> str:
            findings.append(PIIFinding(kind, m.group(0)))
            return f"[{kind.upper()}]"

        text = pattern.sub(sub, text)
    return text, findings

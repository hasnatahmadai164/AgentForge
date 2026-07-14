import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\w)(?:\+\d{1,2}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)")


def redact(text: str) -> tuple[str, list[str]]:
    """Replace emails with [EMAIL] and phone numbers with [PHONE].
    Return the clean text and the sorted list of kinds that were found, such as ["email", "phone"]."""
    found = set()
    if EMAIL.search(text):
        found.add("email")
        text = EMAIL.sub("[EMAIL]", text)
    if PHONE.search(text):
        found.add("phone")
        text = PHONE.sub("[PHONE]", text)
    return text, sorted(found)

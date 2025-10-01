from dataclasses import dataclass, field

from agentforge.errors import GuardrailViolation


@dataclass
class ModerationPolicy:
    blocked_terms: list[str] = field(default_factory=list)
    max_chars: int = 20_000
    min_chars: int = 1


def check_text(text: str, policy: ModerationPolicy) -> list[str]:
    reasons: list[str] = []
    stripped = text.strip()
    if len(stripped) < policy.min_chars:
        reasons.append("empty input")
    if len(text) > policy.max_chars:
        reasons.append(f"input longer than {policy.max_chars} characters")
    lowered = text.lower()
    for term in policy.blocked_terms:
        if term.lower() in lowered:
            reasons.append(f"blocked term: {term}")
    return reasons


def enforce(text: str, policy: ModerationPolicy) -> str:
    reasons = check_text(text, policy)
    if reasons:
        raise GuardrailViolation("input rejected", reasons)
    return text

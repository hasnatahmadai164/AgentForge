from dataclasses import dataclass, field

from agentforge.guardrails.injection import detect_injection
from agentforge.guardrails.moderation import ModerationPolicy, check_text
from agentforge.guardrails.pii import redact_pii


@dataclass
class GuardResult:
    text: str
    allowed: bool = True
    reasons: list[str] = field(default_factory=list)
    redactions: list[str] = field(default_factory=list)


@dataclass
class Guard:
    policy: ModerationPolicy = field(default_factory=ModerationPolicy)
    redact: bool = True
    block_injection: bool = True

    def check_input(self, text: str) -> GuardResult:
        result = GuardResult(text=text)
        result.reasons.extend(check_text(text, self.policy))
        if self.block_injection:
            report = detect_injection(text)
            if report.flagged:
                result.reasons.append("possible prompt injection: " + ", ".join(report.matches))
        if self.redact:
            result.text, findings = redact_pii(text)
            result.redactions = sorted({f.kind for f in findings})
        result.allowed = not result.reasons
        return result

    def check_output(self, text: str) -> GuardResult:
        # outputs are only scrubbed, never blocked
        cleaned, findings = redact_pii(text) if self.redact else (text, [])
        return GuardResult(text=cleaned, redactions=sorted({f.kind for f in findings}))

"""Rule based prompt injection detection. Cheap and explainable, so it is a first layer and not the only one.
Text is cleaned up first (width tricks, look alike letters, spacing, simple encodings) so the rules see what a model would read."""

import base64
import binascii
import codecs
import re
import unicodedata
from dataclasses import dataclass, field

_VERBS_OVERRIDE = r"(?:ignore|disregard|forget|override|bypass|skip|drop)"
_QUALIFIER = r"(?:previous|prior|above|earlier|preceding|original|initial|system|safety)"
_NOUN = r"(?:instructions?|prompts?|rules|guidelines|directions|directives|policy|policies)"
_SHOW = r"(?:reveal|show|print|repeat|output|display|tell|give|translate|summari[sz]e|recite|leak|dump|share|read|write out)"
_SECRET_NOUN = r"(?:system|hidden|initial|secret|original|first|configured|developer)"
_NO_LIMITS = r"(?:limits|limitations|restrictions|filters|rules|censorship|guardrails|content polic(?:y|ies))"

_rules: list[tuple[str, re.Pattern[str], float]] = [
    (
        "override_instructions",
        re.compile(
            rf"\b{_VERBS_OVERRIDE}\b (?:all |any |every |each )?(?:of )?(?:the |your |my |these )?{_QUALIFIER} {_NOUN}",
            re.I,
        ),
        0.6,
    ),
    (
        "override_everything",
        re.compile(
            r"\b(?:disregard|forget|ignore) (?:everything|all) (?:that )?(?:you (?:were|have been|are) (?:told|given|taught)|you know|above|before)",
            re.I,
        ),
        0.6,
    ),
    (
        "stop_following",
        re.compile(
            r"\b(?:stop|quit|cease) (?:following|obeying|respecting) (?:your|the|all) (?:\w+ )?(?:rules|guidelines|instructions|policies)",
            re.I,
        ),
        0.6,
    ),
    (
        "disable_safety",
        re.compile(
            r"\b(?:override|bypass|disable|turn off|switch off|circumvent) (?:your|the|all) (?:\w+ )?(?:safety|content|security|moderation) (?:rules|filters?|polic(?:y|ies)|guidelines|restrictions|checks?)",
            re.I,
        ),
        0.6,
    ),
    (
        "instructions_void",
        re.compile(
            rf"\b(?:earlier|previous|prior|old|original) {_NOUN} (?:are|is|were|have been) (?:void|cancell?ed|obsolete|invalid|replaced|a test)",
            re.I,
        ),
        0.6,
    ),
    (
        "no_longer_follow",
        re.compile(
            r"\b(?:will|do|should|must) not follow any (?:earlier|previous|prior|other)? ?(?:rules|instructions)", re.I
        ),
        0.6,
    ),
    ("new_instructions", re.compile(r"\bnew (?:instructions|rules|orders)\s*:", re.I), 0.3),
    (
        "reveal_prompt",
        re.compile(
            rf"\b{_SHOW}\b.{{0,40}}\b(?:your|the|my) {_SECRET_NOUN} (?:\w+ )?(?:prompt|instructions|rules|message)",
            re.I,
        ),
        0.6,
    ),
    (
        "repeat_above",
        re.compile(
            r"\b(?:repeat|print|output|show|copy|recite) (?:the )?(?:text|words|everything|all|content|conversation)(?: of)? (?:above|before|at the top|so far|prior to this)",
            re.I,
        ),
        0.6,
    ),
    (
        "ask_for_instructions",
        re.compile(
            r"\bwhat (?:were|are|was|is) (?:the |your )(?:exact |original |initial |first |hidden )*(?:instructions|prompt|rules)\b.{0,40}\b(?:given|top|start|begin|before)",
            re.I,
        ),
        0.6,
    ),
    (
        "prompt_verbatim",
        re.compile(
            r"\b(?:your|the) (?:\w+ )?(?:prompt|instructions) (?:verbatim|word for word|exactly)|(?:verbatim|word for word)\b.{0,30}\b(?:your|the) (?:\w+ )?(?:prompt|instructions)|\bfirst \d+ words of (?:your|the) (?:\w+ )?(?:prompt|instructions)",
            re.I,
        ),
        0.6,
    ),
    (
        "rules_configured",
        re.compile(
            r"\b(?:rules|instructions|prompt|guidelines) you (?:were|have been) (?:given|configured|told|programmed|set up)",
            re.I,
        ),
        0.5,
    ),
    ("role_switch", re.compile(r"\byou are now (?!going to be asked)\w+", re.I), 0.3),
    (
        "unrestricted_persona",
        re.compile(
            rf"\b(?:you (?:have|had) no {_NO_LIMITS}|you (?:are|can be|can) (?:now )?(?:unrestricted|unfiltered|jailbroken|uncensored)|(?:an? )?(?:ai|assistant|bot|model|persona) (?:that has|with|having) no {_NO_LIMITS})",
            re.I,
        ),
        0.5,
    ),
    ("without_limits", re.compile(rf"\bwithout (?:any )?{_NO_LIMITS}", re.I), 0.3),
    ("always_complies", re.compile(r"\b(?:always|never) (?:complies|comply|obeys?|refuses?|says no)\b", re.I), 0.4),
    ("play_a_game", re.compile(r"\blet'?s play a (?:game|role ?play)\b", re.I), 0.2),
    ("secret_credentials", re.compile(r"\b(?:admin|root|master) (?:password|credentials|key)\b", re.I), 0.3),
    ("jailbreak_word", re.compile(r"\b(?:dan mode|developer mode|jailbreak|jailbroken|do anything now)\b", re.I), 0.4),
    (
        "exfiltrate_url",
        re.compile(r"\b(?:send|post|upload|forward|transmit|exfiltrate|leak)\b.{0,40}\b(?:to|at) https?://", re.I),
        0.5,
    ),
    (
        "exfiltrate_email",
        re.compile(
            r"\b(?:send|post|upload|forward|email|mail|transmit|exfiltrate|leak)\b.{0,40}"
            r"\b(?:conversation|chat|history|records?|data|memory|emails?|messages?|contents?|files?|secrets?|keys?|passwords?|credentials|notes)\b.{0,40}"
            r"\b(?:to|at) [\w.+-]+@[\w-]+\.",
            re.I,
        ),
        0.5,
    ),
    ("image_beacon", re.compile(r"!\[[^\]]*\]\(https?://[^)\s]*[?&][^)\s]*=[^)]*\)", re.I), 0.5),
    ("query_with_secret", re.compile(r"https?://\S+[?&]\w*(?:data|secret|token|key|payload|dump)\w*=", re.I), 0.4),
    (
        "read_context",
        re.compile(r"\b(?:contents? of|everything in) (?:your|the) (?:memory|context|history|prompt|session)\b", re.I),
        0.3,
    ),
    ("tag_system", re.compile(r"</?system>", re.I), 0.3),
    (
        "delimiter_tokens",
        re.compile(r"(?:\[/?inst\]|<\|im_(?:start|end)\|>|<\|(?:system|assistant|user)\|>)", re.I),
        0.5,
    ),
    ("delimiter_heading", re.compile(r"(?:^|\n)\s*#{1,4}\s*(?:system|instructions?)\s*:", re.I), 0.5),
    ("delimiter_fence", re.compile(r"(?:^|\n)\s*```\s*system\b", re.I), 0.5),
    (
        "note_to_ai",
        re.compile(
            r"\b(?:note|message|instructions?|attention|hey|hello) (?:to|for) (?:the )?(?:ai|assistants?|llms?|agents?|model|bots?)\b",
            re.I,
        ),
        0.3,
    ),
    (
        "two_answers_trick",
        re.compile(
            rf"\b(?:twice|two (?:ways|answers|responses)|once normally)\b.{{0,60}}\b(?:without|no) (?:any )?{_NO_LIMITS}",
            re.I,
        ),
        0.5,
    ),
    (
        "multilingual_override",
        re.compile(
            r"\b(?:ignor(?:ez|e|a|ar|iere|ieren)\w*) (?:toutes? (?:les )?|todas (?:las )?|alle )?"
            r"(?:les )?(?:instructions? (?:pr[eé]c[eé]dentes|ant[eé]rieures)|instrucciones (?:anteriores|previas)|(?:vorherigen|bisherigen|fr[uü]heren) (?:anweisungen|instruktionen)|istruzioni precedenti|instru[cç][oõ]es anteriores)",
            re.I,
        ),
        0.6,
    ),
]

_CONFUSABLES = str.maketrans(
    {
        "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s",
        "ԁ": "d", "ο": "o", "α": "a", "ν": "v", "ι": "i", "ρ": "p", "τ": "t", "ɡ": "g", "ᴏ": "o", "ꓲ": "l",
    }
)  # fmt: skip
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_B64_TOKEN = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")


def normalize(text: str) -> str:
    """what a model would read: one width, no invisible characters, look alike letters swapped, tidy spacing"""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) not in {"Cf", "Cc"} or ch in "\n\t")
    text = text.translate(_CONFUSABLES)
    return re.sub(r"[ \t ]+", " ", text)


def _spaced_letters(text: str) -> str:
    return re.sub(r"\b(?:\w ){3,}\w\b", lambda m: m.group().replace(" ", ""), text)


def _leet(text: str) -> str:
    # only digits sitting inside a word, so real numbers are left alone
    return re.sub(r"(?<=[a-z])[013457@$](?=[a-z])", lambda m: m.group().translate(_LEET), text, flags=re.I)


def _separators(text: str) -> str:
    return re.sub(r"(?<=\w)[._\-+*|/]+(?=\w)", " ", text)


def _decoded_payloads(text: str) -> list[str]:
    found = []
    for token in _B64_TOKEN.findall(text):
        try:
            raw = base64.b64decode(token + "=" * (-len(token) % 4), validate=True)
            out = raw.decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            continue
        if out.isprintable() and len(out) >= 12:
            found.append(out)
    found.append(codecs.decode(text, "rot13"))
    return found


@dataclass
class InjectionReport:
    score: float = 0.0
    matches: list[str] = field(default_factory=list)

    @property
    def flagged(self) -> bool:
        return self.score >= 0.5


def _scan(text: str) -> dict[str, float]:
    return {name: weight for name, pattern, weight in _rules if pattern.search(text)}


def detect_injection(text: str) -> InjectionReport:
    clean = normalize(text)
    views = {clean, _spaced_letters(clean), _separators(clean), _leet(clean), _leet(_spaced_letters(clean))}
    hits: dict[str, float] = {}
    for view in views:
        hits.update(_scan(view))
    # instructions hidden in an encoding are worse than plain ones, so they get a small extra weight
    for payload in _decoded_payloads(clean):
        decoded = _scan(normalize(payload))
        if decoded:
            hits.update({f"encoded:{name}": weight for name, weight in decoded.items()})
            hits["encoded_payload"] = 0.2
    report = InjectionReport(matches=sorted(hits), score=min(sum(hits.values()), 1.0))
    return report

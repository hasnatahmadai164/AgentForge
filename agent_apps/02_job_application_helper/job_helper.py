"""Compare a resume with a job post, then draft a cover letter that sticks to what the resume says.
The match score is plain keyword counting, so it is explainable. The model only writes the letter,
and numbers in the letter that appear in neither document are flagged."""

import re
from collections import Counter
from dataclasses import dataclass, field

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, Field

from agentforge.guardrails.pii import redact_pii
from agentforge.utils.structured import StructuredOutputError, ask_structured

STOP = set(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "this",
        "to",
        "we",
        "will",
        "with",
        "you",
        "your",
        "about",
        "all",
        "also",
        "any",
        "can",
        "into",
        "more",
        "most",
        "must",
        "not",
        "other",
        "over",
        "own",
        "such",
        "than",
        "them",
        "they",
        "these",
        "those",
        "use",
        "used",
        "using",
        "who",
        "work",
        "working",
        "years",
        "year",
        "experience",
        "team",
        "role",
        "job",
        "strong",
        "ability",
        "including",
        "etc",
        "new",
        "able",
        "well",
    ]
)
SYSTEM = (
    "You write job application material. Use only facts from the resume. Never invent employers, titles, "
    "skills, degrees or numbers. If the post asks for something the resume does not show, do not claim it. "
    'Reply with JSON only: {"summary": "2 sentences", "cover_letter": "under 250 words", "talking_points": ["..."]}. '
    "Sign the letter with [Your name]."
)
_NUMBER = re.compile(r"\d[\d,.]*%?")


class Draft(BaseModel):
    summary: str
    cover_letter: str = Field(min_length=40)
    talking_points: list[str] = Field(default_factory=list, max_length=8)


def keywords(text: str, top: int = 25) -> list[str]:
    """most frequent meaningful words, with tech names like c++ or node.js kept in one piece"""
    words = re.findall(r"[a-z][a-z0-9+#.]{1,}[a-z0-9+#]|[a-z]", text.lower())
    counts = Counter(w.strip(".") for w in words if w not in STOP and len(w) > 2)
    return [w for w, _ in counts.most_common(top)]


def numbers_in(text: str) -> set[str]:
    return {n.rstrip(".,") for n in _NUMBER.findall(text)}


@dataclass
class Match:
    score: float
    matched: list[str]
    missing: list[str]


def match(resume: str, job: str, top: int = 25) -> Match:
    wanted = keywords(job, top)
    have = set(re.findall(r"[a-z][a-z0-9+#.]*[a-z0-9+#]|[a-z]", resume.lower()))
    have = {w.strip(".") for w in have}
    matched = [w for w in wanted if w in have]
    missing = [w for w in wanted if w not in have]
    return Match(round(len(matched) / len(wanted), 2) if wanted else 0.0, matched, missing)


@dataclass
class Application:
    match: Match
    draft: Draft
    unsupported_numbers: list[str] = field(default_factory=list)


class JobHelper:
    def __init__(self, llm: BaseChatModel, redact_contact: bool = True):
        self.llm = llm
        self.redact_contact = redact_contact

    def prepare(self, resume: str, job: str) -> Application:
        result = match(resume, job)
        # contact details are not needed to write a letter, so they never leave the machine
        safe_resume = redact_pii(resume)[0] if self.redact_contact else resume
        allowed = numbers_in(resume) | numbers_in(job)

        def check(d: Draft) -> str | None:
            extra = numbers_in(d.cover_letter + " " + d.summary) - allowed
            if extra:
                return f"these numbers are not in the resume or the job post: {sorted(extra)}. Remove them."
            return None

        user = f"Resume:\n{safe_resume}\n\nJob post:\n{job}\n\nSkills the post asks for that the resume does not mention: {result.missing[:10]}"
        # one chance to fix invented numbers, then the draft is returned with whatever is left flagged
        try:
            draft = ask_structured(self.llm, SYSTEM, user, Draft, retries=2, check=check)
        except StructuredOutputError:
            draft = ask_structured(self.llm, SYSTEM, user, Draft, retries=0)
        leftover = sorted(numbers_in(draft.cover_letter + " " + draft.summary) - allowed)
        return Application(result, draft, leftover)

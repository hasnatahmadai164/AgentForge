from collections import Counter

from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.utils.json_utils import extract_json
from agentforge.utils.text import normalize_ws, words


def exact_match(prediction: str, reference: str) -> float:
    return float(normalize_ws(prediction).lower() == normalize_ws(reference).lower())


def token_f1(prediction: str, reference: str) -> float:
    p, r = Counter(words(prediction)), Counter(words(reference))
    overlap = sum((p & r).values())
    if not overlap:
        return 0.0
    precision = overlap / sum(p.values())
    recall = overlap / sum(r.values())
    return 2 * precision * recall / (precision + recall)


def contains_all(prediction: str, required: list[str]) -> float:
    if not required:
        return 1.0
    low = prediction.lower()
    return sum(1 for item in required if item.lower() in low) / len(required)


def context_recall(contexts: list[str], reference: str) -> float:
    """share of reference words that show up somewhere in the retrieved context"""
    ref = set(words(reference))
    if not ref:
        return 1.0
    seen = set(words(" ".join(contexts)))
    return len(ref & seen) / len(ref)


JUDGE = (
    "You grade answers. Score the answer from 1 (wrong) to 5 (fully correct and complete) "
    'compared with the reference. Reply with json only: {{"score": n, "reason": "..."}}\n\n'
    "Question: {question}\nReference: {reference}\nAnswer: {answer}"
)


def llm_judge(llm: BaseChatModel, question: str, answer: str, reference: str) -> float:
    raw = llm.invoke(JUDGE.format(question=question, reference=reference, answer=answer)).content
    try:
        score = float(extract_json(str(raw))["score"])
    except (ValueError, KeyError, TypeError):
        return 0.0
    return max(0.0, min(1.0, (score - 1) / 4))

from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.utils.json_utils import extract_json
from agentforge.utils.text import words


def lexical_rerank(query: str, docs: list[Document], top_n: int = 4) -> list[Document]:
    q = set(words(query))
    if not q:
        return docs[:top_n]

    def score(doc: Document) -> float:
        d = set(words(doc.page_content))
        return len(q & d) / (len(q) ** 0.5 * max(len(d), 1) ** 0.25)

    return sorted(docs, key=score, reverse=True)[:top_n]


JUDGE_PROMPT = (
    "Rate how useful each passage is for answering the question, from 0 (useless) to 10 (perfect).\n"
    'Reply with json only: {{"scores": [n, n, ...]}} in the same order as the passages.\n\n'
    "Question: {question}\n\nPassages:\n{passages}"
)


def llm_rerank(llm: BaseChatModel, query: str, docs: list[Document], top_n: int = 4) -> list[Document]:
    if not docs:
        return []
    passages = "\n".join(f"[{i}] {d.page_content[:500]}" for i, d in enumerate(docs))
    raw = llm.invoke(JUDGE_PROMPT.format(question=query, passages=passages)).content
    try:
        scores = extract_json(str(raw))["scores"]
        if len(scores) != len(docs):
            raise ValueError("score count mismatch")
    except (ValueError, KeyError, TypeError):
        # model gave us junk, keep the retriever order rather than failing the request
        return docs[:top_n]
    order = sorted(range(len(docs)), key=lambda i: float(scores[i]), reverse=True)
    return [docs[i] for i in order[:top_n]]

from dataclasses import dataclass, field

from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.rag.citations import cited_documents, format_context
from agentforge.rag.prompts import ANSWER_PROMPT

NO_CONTEXT = "I could not find anything relevant in the indexed documents."


@dataclass
class Source:
    id: int
    source: str
    page: int | None
    snippet: str


@dataclass
class RagAnswer:
    text: str
    sources: list[Source] = field(default_factory=list)
    used_docs: list[Document] = field(default_factory=list)


def to_sources(docs: list[Document], snippet_len: int = 160) -> list[Source]:
    return [
        Source(i, str(d.metadata.get("source", "unknown")), d.metadata.get("page"), d.page_content[:snippet_len])
        for i, d in enumerate(docs, start=1)
    ]


def generate_answer(llm: BaseChatModel, question: str, docs: list[Document]) -> RagAnswer:
    if not docs:
        return RagAnswer(NO_CONTEXT)
    messages = ANSWER_PROMPT.format_messages(context=format_context(docs), question=question)
    text = str(llm.invoke(messages).content).strip()
    cited = cited_documents(text, docs)
    # fall back to everything we showed the model when it forgot to cite
    shown = cited or docs
    return RagAnswer(text, to_sources(shown), shown)

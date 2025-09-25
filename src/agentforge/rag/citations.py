import re

from langchain_core.documents import Document

_marker = re.compile(r"\[(\d+)\]")


def format_context(docs: list[Document]) -> str:
    parts = []
    for i, doc in enumerate(docs, start=1):
        source = doc.metadata.get("source", "unknown")
        page = doc.metadata.get("page")
        label = f"{source}, page {page}" if page else str(source)
        parts.append(f"[{i}] ({label})\n{doc.page_content.strip()}")
    return "\n\n".join(parts)


def cited_documents(answer: str, docs: list[Document]) -> list[Document]:
    used = {int(n) for n in _marker.findall(answer)}
    return [d for i, d in enumerate(docs, start=1) if i in used]

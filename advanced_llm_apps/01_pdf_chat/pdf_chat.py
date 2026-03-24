"""Chat with uploaded PDFs. Every answer points back to file name and page number."""

import io
from dataclasses import dataclass, field

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.vectorstores import InMemoryVectorStore
from pypdf import PdfReader

from agentforge.errors import AgentForgeError
from agentforge.rag.answer import NO_CONTEXT, RagAnswer, generate_answer
from agentforge.rag.splitters import add_chunk_ids, split_documents
from agentforge.utils.ids import new_id

MAX_PAGES = 300


class PdfError(AgentForgeError):
    pass


@dataclass
class PdfRecord:
    doc_id: str
    name: str
    pages: int
    chunks: int


@dataclass
class PdfChat:
    llm: BaseChatModel
    embeddings: Embeddings
    max_bytes: int = 10 * 1024 * 1024
    store: InMemoryVectorStore = field(init=False)
    files: dict[str, PdfRecord] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.store = InMemoryVectorStore(self.embeddings)

    def add_pdf(self, name: str, data: bytes) -> PdfRecord:
        if len(data) > self.max_bytes:
            raise PdfError("file is too large")
        if not data.startswith(b"%PDF"):
            raise PdfError("this does not look like a pdf")
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise PdfError("encrypted pdfs are not supported")
            if len(reader.pages) > MAX_PAGES:
                raise PdfError(f"too many pages, the limit is {MAX_PAGES}")
            pages = [(i + 1, (p.extract_text() or "").strip()) for i, p in enumerate(reader.pages)]
        except PdfError:
            raise
        except Exception as exc:  # pypdf raises a zoo of exceptions for broken files
            raise PdfError("could not read the pdf") from exc

        doc_id = new_id("pdf_")
        docs = [
            Document(page_content=text, metadata={"source": name, "page": number, "doc_id": doc_id})
            for number, text in pages
            if text
        ]
        if not docs:
            raise PdfError("no text found, scanned pdfs need ocr first")
        # splitting per page keeps the page number correct on every chunk
        chunks = add_chunk_ids(split_documents(docs, chunk_size=700, overlap=100))
        self.store.add_documents(chunks)
        record = PdfRecord(doc_id, name, len(pages), len(chunks))
        self.files[doc_id] = record
        return record

    def ask(self, question: str, doc_id: str | None = None, k: int = 4) -> RagAnswer:
        if doc_id and doc_id not in self.files:
            raise PdfError("unknown document id")
        hits = self.store.similarity_search(question, k=k * 3 if doc_id else k)
        if doc_id:
            hits = [d for d in hits if d.metadata.get("doc_id") == doc_id][:k]
        if not hits:
            return RagAnswer(text=NO_CONTEXT)
        return generate_answer(self.llm, question, hits)

    def remove(self, doc_id: str) -> None:
        if doc_id not in self.files:
            raise PdfError("unknown document id")
        # the in memory store has no delete by filter, so rebuild without the file
        keep = [d for d in self._all_docs() if d.metadata.get("doc_id") != doc_id]
        self.store = InMemoryVectorStore(self.embeddings)
        if keep:
            self.store.add_documents(keep)
        del self.files[doc_id]

    def _all_docs(self) -> list[Document]:
        return [Document(page_content=row["text"], metadata=row["metadata"]) for row in self.store.store.values()]

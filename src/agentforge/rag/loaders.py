from pathlib import Path

from langchain_core.documents import Document

TEXT_SUFFIXES = {".txt", ".md", ".rst"}


def load_text_file(path: Path) -> Document:
    return Document(page_content=path.read_text(encoding="utf-8"), metadata={"source": path.name})


def load_pdf(path: Path) -> list[Document]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    docs = []
    for i, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            docs.append(Document(page_content=text, metadata={"source": path.name, "page": i + 1}))
    return docs


def load_directory(root: str | Path) -> list[Document]:
    root = Path(root)
    docs: list[Document] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() in TEXT_SUFFIXES:
            docs.append(load_text_file(path))
        elif path.suffix.lower() == ".pdf":
            docs.extend(load_pdf(path))
    return docs


def documents_from_texts(texts: list[str], source: str = "inline") -> list[Document]:
    return [Document(page_content=t, metadata={"source": f"{source}-{i}"}) for i, t in enumerate(texts)]

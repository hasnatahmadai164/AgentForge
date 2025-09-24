import hashlib

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(docs: list[Document], chunk_size: int = 800, overlap: int = 120) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    return add_chunk_ids(chunks)


def add_chunk_ids(chunks: list[Document]) -> list[Document]:
    # stable ids so re-indexing the same file does not create duplicates
    for i, chunk in enumerate(chunks):
        digest = hashlib.sha1(chunk.page_content.encode()).hexdigest()[:10]
        chunk.metadata["chunk_id"] = f"{chunk.metadata.get('source', 'doc')}:{i}:{digest}"
    return chunks

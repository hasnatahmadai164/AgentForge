import json
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.config import Settings
from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store


def local_settings(**overrides) -> Settings:
    """always ollama, no matter what AGENTFORGE_PROVIDER says, so this project never calls a paid api"""
    return Settings(provider="ollama", **overrides)


@dataclass
class OllamaStatus:
    reachable: bool
    available: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return self.reachable and not self.missing


def check_ollama(settings: Settings, client: httpx.Client | None = None) -> OllamaStatus:
    wanted = [settings.ollama_chat_model, settings.ollama_embedding_model]
    own = client is None
    client = client or httpx.Client(timeout=3)
    try:
        resp = client.get(f"{settings.ollama_base_url}/api/tags")
        resp.raise_for_status()
        names = [m["name"] for m in resp.json().get("models", [])]
    except (httpx.HTTPError, ValueError, KeyError):
        return OllamaStatus(reachable=False, missing=wanted)
    finally:
        if own:
            client.close()
    # ollama lists tags like "llama3.1:latest", so compare on the base name too
    have = set(names) | {n.split(":")[0] for n in names}
    return OllamaStatus(True, names, [w for w in wanted if w not in have and w.split(":")[0] not in have])


class LocalRAG:
    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, store_path: str | Path):
        self.llm = llm
        self.embeddings = embeddings
        self.store_path = Path(store_path)
        self.store = build_vector_store([], embeddings)
        self._load()

    def _load(self) -> None:
        if not self.store_path.exists():
            return
        docs = [
            Document(**json.loads(line)) for line in self.store_path.read_text(encoding="utf-8").splitlines() if line
        ]
        if docs:
            self.store.add_documents(docs)

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 500, 60)
        self.store.add_documents(chunks)
        # keep the chunks on disk so a restart re-embeds locally instead of asking for the files again
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        with self.store_path.open("a", encoding="utf-8") as fh:
            for c in chunks:
                fh.write(json.dumps({"page_content": c.page_content, "metadata": c.metadata}) + "\n")
        return len(chunks)

    def ask(self, question: str, k: int = 4) -> RagAnswer:
        return generate_answer(self.llm, question, self.store.similarity_search(question, k=k))

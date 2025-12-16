from collections import defaultdict, deque

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store

CONDENSE = """Given the chat history and a follow up message, rewrite the follow up as a standalone question.
If it is already standalone, return it unchanged. Reply with the question only.

History:
{history}

Follow up: {question}
Standalone question:"""


class ConversationalRAG:
    """follow ups like 'and how long is it?' are useless to a retriever until they are rewritten"""

    def __init__(self, llm: BaseChatModel, embeddings: Embeddings, max_turns: int = 6):
        self.llm = llm
        self.store = build_vector_store([], embeddings)
        self.sessions: dict[str, deque[tuple[str, str]]] = defaultdict(lambda: deque(maxlen=max_turns))

    def ingest(self, docs: list[Document]) -> int:
        chunks = split_documents(docs, 500, 60)
        self.store.add_documents(chunks)
        return len(chunks)

    def condense(self, session_id: str, question: str) -> str:
        turns = self.sessions[session_id]
        if not turns:
            return question
        history = "\n".join(f"User: {q}\nAssistant: {a}" for q, a in turns)
        rewritten = str(self.llm.invoke(CONDENSE.format(history=history, question=question)).content).strip()
        return rewritten or question

    def ask(self, session_id: str, question: str, k: int = 4) -> tuple[RagAnswer, str]:
        standalone = self.condense(session_id, question)
        docs = self.store.similarity_search(standalone, k=k)
        answer = generate_answer(self.llm, standalone, docs)
        self.sessions[session_id].append((question, answer.text))
        return answer, standalone

    def forget(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnablePassthrough
from langchain_core.runnables.history import RunnableWithMessageHistory

from agentforge.memory import SQLiteChatHistory, window_messages

PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", "You are a friendly assistant. Keep answers short and remember what the user told you."),
        MessagesPlaceholder("history"),
        ("human", "{input}"),
    ]
)


class MemoryChat:
    def __init__(self, llm: BaseChatModel, db_path: str = "chat_history.db", keep_last: int = 10):
        self.db_path = db_path
        # only the last few turns go to the model, the full log stays in sqlite
        trimmed = RunnablePassthrough.assign(history=lambda x: window_messages(x["history"], keep_last))
        self._chain = RunnableWithMessageHistory(
            trimmed | PROMPT | llm,
            self._history,
            input_messages_key="input",
            history_messages_key="history",
        )

    def _history(self, session_id: str) -> SQLiteChatHistory:
        return SQLiteChatHistory(session_id, self.db_path)

    def ask(self, session_id: str, text: str) -> str:
        reply = self._chain.invoke({"input": text}, config={"configurable": {"session_id": session_id}})
        return str(reply.content)

    def history(self, session_id: str) -> list[BaseMessage]:
        return self._history(session_id).messages

    def reset(self, session_id: str) -> None:
        self._history(session_id).clear()

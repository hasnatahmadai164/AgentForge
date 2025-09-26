from langchain_core.prompts import ChatPromptTemplate

ANSWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You answer questions using only the numbered context passages. "
            "Cite passages like [1] or [2]. If the context does not contain the answer, "
            "say you do not know instead of guessing.",
        ),
        ("human", "Context:\n{context}\n\nQuestion: {question}"),
    ]
)

REWRITE_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", "Rewrite the user question as a short standalone search query. Reply with the query only."),
        ("human", "{question}"),
    ]
)

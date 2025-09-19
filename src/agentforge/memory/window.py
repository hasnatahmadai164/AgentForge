from langchain_core.messages import BaseMessage, trim_messages


def window_messages(messages: list[BaseMessage], keep_last: int = 10) -> list[BaseMessage]:
    """keep the system message plus the last N messages, always starting on a human turn"""
    return trim_messages(
        messages,
        strategy="last",
        token_counter=len,
        max_tokens=keep_last,
        start_on="human",
        include_system=True,
        allow_partial=False,
    )

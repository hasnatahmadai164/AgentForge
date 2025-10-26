"""OpenAI runs these tools on its own servers, so there is no code to execute here.
Pass the dicts to bind_tools on a ChatOpenAI model that uses the Responses api:

    llm = ChatOpenAI(model="gpt-4o-mini", use_responses_api=True).bind_tools([openai_web_search()])

They only work with the openai provider, not with ollama."""

from typing import Any


def openai_web_search(context_size: str = "medium") -> dict[str, Any]:
    if context_size not in {"low", "medium", "high"}:
        raise ValueError("context_size is low, medium or high")
    return {"type": "web_search_preview", "search_context_size": context_size}


def openai_code_interpreter() -> dict[str, Any]:
    return {"type": "code_interpreter", "container": {"type": "auto"}}

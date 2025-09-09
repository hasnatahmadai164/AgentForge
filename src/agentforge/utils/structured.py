from collections.abc import Callable
from typing import TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from agentforge.errors import AgentForgeError
from agentforge.utils.json_utils import extract_json

M = TypeVar("M", bound=BaseModel)


class StructuredOutputError(AgentForgeError):
    pass


def ask_structured(
    llm: BaseChatModel,
    system: str,
    user: str,
    model: type[M],
    retries: int = 2,
    check: Callable[[M], str | None] | None = None,
) -> M:
    """Ask for json and validate it. When the answer does not parse, or `check` returns a complaint,
    the problem is sent back to the model so it can fix its own output. Gives up after `retries` fixes."""
    messages: list[BaseMessage] = [SystemMessage(content=system), HumanMessage(content=user)]
    problem = ""
    for _ in range(retries + 1):
        reply = llm.invoke(messages)
        text = str(reply.content)
        try:
            value = model.model_validate(extract_json(text))
        except (ValueError, ValidationError) as exc:
            problem = f"the json was not valid: {str(exc)[:300]}"
        else:
            complaint = check(value) if check else None
            if complaint is None:
                return value
            problem = complaint
        messages += [
            AIMessage(content=text),
            HumanMessage(content=f"That did not work: {problem}\nReply with corrected json only."),
        ]
    raise StructuredOutputError(f"the model did not produce valid output: {problem}")

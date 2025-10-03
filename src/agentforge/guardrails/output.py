from typing import TypeVar

from pydantic import BaseModel, ValidationError

from agentforge.utils.json_utils import extract_json

M = TypeVar("M", bound=BaseModel)


def parse_model(text: str, model: type[M]) -> M | None:
    """returns None instead of raising so callers can decide to retry"""
    try:
        return model.model_validate(extract_json(text))
    except (ValueError, ValidationError):
        return None


def limit_output(text: str, max_chars: int = 4000) -> str:
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars].rsplit(" ", 1)[0]
    return cut + " [truncated]"

from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.config import Settings, get_settings
from agentforge.llm.factory import get_chat_model, get_embeddings


def settings_dep() -> Settings:
    return get_settings()


@lru_cache
def get_llm() -> BaseChatModel:
    return get_chat_model()


@lru_cache
def get_embedder() -> Embeddings:
    return get_embeddings()

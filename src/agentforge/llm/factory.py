from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.config import Settings, get_settings
from agentforge.errors import ConfigError
from agentforge.llm.fake import FakeChatModel, HashEmbeddings


def get_chat_model(
    settings: Settings | None = None,
    *,
    model: str | None = None,
    temperature: float | None = None,
    **kwargs: Any,
) -> BaseChatModel:
    s = settings or get_settings()
    temp = s.temperature if temperature is None else temperature

    if s.provider == "openai":
        if s.openai_api_key is None:
            raise ConfigError("OPENAI_API_KEY is not set (or switch AGENTFORGE_PROVIDER to ollama)")
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model or s.chat_model,
            temperature=temp,
            api_key=s.openai_api_key,
            base_url=s.openai_base_url,
            timeout=s.request_timeout,
            max_retries=s.max_retries,
            **kwargs,
        )

    if s.provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model or s.ollama_chat_model,
            temperature=temp,
            base_url=s.ollama_base_url,
            **kwargs,
        )

    return FakeChatModel()


def get_embeddings(settings: Settings | None = None) -> Embeddings:
    s = settings or get_settings()

    if s.provider == "openai":
        if s.openai_api_key is None:
            raise ConfigError("OPENAI_API_KEY is not set (or switch AGENTFORGE_PROVIDER to ollama)")
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(
            model=s.embedding_model,
            api_key=s.openai_api_key,
            base_url=s.openai_base_url,
            timeout=s.request_timeout,
            max_retries=s.max_retries,
        )

    if s.provider == "ollama":
        from langchain_ollama import OllamaEmbeddings

        return OllamaEmbeddings(model=s.ollama_embedding_model, base_url=s.ollama_base_url)

    return HashEmbeddings()

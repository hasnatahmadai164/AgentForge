import pytest

from agentforge.config import Settings
from agentforge.errors import ConfigError
from agentforge.llm.factory import get_chat_model, get_embeddings
from agentforge.llm.fake import FakeChatModel, HashEmbeddings


def test_fake_provider_gives_fake_model():
    s = Settings(_env_file=None, provider="fake")
    assert isinstance(get_chat_model(s), FakeChatModel)
    assert isinstance(get_embeddings(s), HashEmbeddings)


def test_openai_without_key_fails_clearly():
    s = Settings(_env_file=None, provider="openai", openai_api_key=None)
    with pytest.raises(ConfigError):
        get_chat_model(s)
    with pytest.raises(ConfigError):
        get_embeddings(s)


def test_openai_model_builds_with_key():
    s = Settings(_env_file=None, provider="openai", openai_api_key="sk-test-123")
    model = get_chat_model(s, temperature=0.3)
    assert model.model_name == "gpt-4o-mini"
    assert model.temperature == 0.3


def test_ollama_model_builds_without_network():
    s = Settings(_env_file=None, provider="ollama")
    model = get_chat_model(s)
    assert model.model == "llama3.1"

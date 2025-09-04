import pytest

from agentforge.config import Settings


def test_defaults_are_safe():
    s = Settings(_env_file=None)
    assert s.temperature == 0.0
    assert s.api_key_list == []


def test_api_keys_split_and_strip():
    s = Settings(_env_file=None, api_keys=" a, b ,,c ")
    assert s.api_key_list == ["a", "b", "c"]


def test_active_model_follows_provider():
    assert Settings(_env_file=None, provider="ollama").active_chat_model == "llama3.1"
    assert Settings(_env_file=None, provider="openai").active_chat_model == "gpt-4o-mini"


def test_temperature_is_bounded():
    with pytest.raises(ValueError):
        Settings(_env_file=None, temperature=5)

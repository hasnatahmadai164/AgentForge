from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["openai", "ollama", "fake"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AGENTFORGE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["dev", "test", "prod"] = "dev"
    provider: Provider = "openai"

    # openai
    chat_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    openai_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_API_KEY", "AGENTFORGE_OPENAI_API_KEY"),
    )
    openai_base_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_BASE_URL", "AGENTFORGE_OPENAI_BASE_URL"),
    )

    # ollama
    ollama_chat_model: str = "llama3.1"
    ollama_embedding_model: str = "nomic-embed-text"
    ollama_base_url: str = "http://localhost:11434"

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    request_timeout: float = 60.0
    max_retries: int = 3

    # vector store
    vector_store: Literal["memory", "chroma"] = "memory"
    chroma_dir: Path = Path(".chroma")
    data_dir: Path = Path("data")

    # api
    api_keys: str = ""  # comma separated, empty means auth is off
    rate_limit_per_minute: int = Field(default=60, ge=1)
    cors_origins: str = ""
    max_request_bytes: int = 2_000_000

    # shared state, leave empty to keep everything in process
    redis_url: SecretStr | None = None
    database_url: SecretStr | None = None

    log_level: str = "INFO"
    log_json: bool = False

    @property
    def api_key_list(self) -> list[str]:
        return [k.strip() for k in self.api_keys.split(",") if k.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def active_chat_model(self) -> str:
        if self.provider == "ollama":
            return self.ollama_chat_model
        return self.chat_model


@lru_cache
def get_settings() -> Settings:
    return Settings()

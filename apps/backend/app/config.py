from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )
    database_url: str = "postgresql+psycopg://smartin:smartin_local_only@localhost:5432/smartin"
    hafas_adapter_url: str = "http://localhost:3001"
    mistral_api_key: SecretStr = SecretStr("")
    mistral_model: str = ""
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )
    database_url: str = "postgresql+psycopg://smartin:smartin_local_only@localhost:5432/smartin"
    hafas_adapter_url: str = "http://localhost:3001"
    wienerlinien_base_url: str = "https://www.wienerlinien.at/ogd_realtime"
    wienerlinien_stops_csv: Path = (
        Path(__file__).resolve().parent.parent / "data" / "wienerlinien-ogd-haltestellen.csv"
    )
    mistral_api_key: SecretStr = SecretStr("")
    mistral_model: str = ""
    # Eigener Schlüssel für Voxtral; leer: `mistral_api_key` gilt auch dafür.
    mistral_transcription_api_key: SecretStr = SecretStr("")
    mistral_transcription_model: str = "voxtral-mini-transcribe-3"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()

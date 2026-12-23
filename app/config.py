from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    log_level: str = "INFO"
    database_url: str
    webhook_secret: str
    crm_base_url: str = "http://127.0.0.1:8000"
    llm_provider: str = "mock"
    embedding_provider: str = "mock"
    gemini_api_key: str = ""
    triage_confidence_threshold: float = 0.75

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

@lru_cache
def get_settings() -> Settings:
    return Settings()
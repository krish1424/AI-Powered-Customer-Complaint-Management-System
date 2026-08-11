from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./complaints.db"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.1-8b-instant"
    frontend_origins: str = "http://localhost:5173"
    max_upload_size_mb: int = 10
    log_level: str = "INFO"

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

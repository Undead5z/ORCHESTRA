"""Typed application configuration loaded from backend/.env or environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, HttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
STORAGE_DIR = PROJECT_ROOT / "storage"


class Settings(BaseSettings):
    """Settings shared by the API, scripts, and future agent services."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ORCHESTRA"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = False

    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    frontend_url: str = "http://localhost:5173"

    openrouter_api_key: str | None = None
    openrouter_base_url: HttpUrl = "https://openrouter.ai/api/v1"
    llm_model: str = ""
    llm_timeout_seconds: float = Field(default=60, gt=0, le=300)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_temperature: float = Field(default=0.2, ge=0, le=2)

    max_agent_steps: int = Field(default=30, ge=1, le=500)
    max_correction_attempts: int = Field(default=3, ge=0, le=20)
    database_url: str = "sqlite:///./orchestra.db"
    log_level: str = "INFO"

    @field_validator("openrouter_api_key", mode="before")
    @classmethod
    def normalize_api_key(cls, value: str | None) -> str | None:
        """Treat blank environment values as absent credentials."""
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL must be a standard Python logging level")
        return normalized

    @property
    def storage_dir(self) -> Path:
        return STORAGE_DIR

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def artifacts_dir(self) -> Path:
        return self.storage_dir / "artifacts"

    @property
    def missions_dir(self) -> Path:
        return self.storage_dir / "missions"

    @property
    def logs_dir(self) -> Path:
        return self.storage_dir / "logs"

    @property
    def is_llm_configured(self) -> bool:
        return self.openrouter_api_key is not None and bool(self.llm_model.strip())


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance; clear cache in tests after env changes."""
    return Settings()

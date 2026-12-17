"""Typed application configuration loaded from backend/.env or environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, HttpUrl, field_validator, model_validator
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

    llm_provider: str = "openrouter"
    llm_allow_provider_fallback: bool = False
    ollama_base_url: HttpUrl = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_timeout_seconds: float = Field(default=300, gt=0, le=900)
    ollama_context_length: int = Field(default=4096, ge=1024, le=32768)
    ollama_keep_alive: str = "10m"
    ollama_structured_output_mode: str = "json_schema"

    openrouter_api_key: str | None = None
    openrouter_base_url: HttpUrl = "https://openrouter.ai/api/v1"
    llm_model: str = ""
    llm_timeout_seconds: float = Field(default=60, gt=0, le=300)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_temperature: float = Field(default=0.2, ge=0, le=2)
    llm_max_output_tokens: int = Field(default=2048, ge=128, le=16384)
    llm_structured_output_retries: int = Field(default=1, ge=0, le=3)
    llm_structured_output_mode: str = "auto"

    manager_model: str = ""
    research_model: str = ""
    execution_model: str = ""
    critic_model: str = ""
    verification_model: str = ""
    reporting_model: str = ""
    manager_max_output_tokens: int = Field(default=2048, ge=128, le=16384)
    research_max_output_tokens: int = Field(default=2048, ge=128, le=16384)
    execution_max_output_tokens: int = Field(default=1536, ge=128, le=16384)
    critic_max_output_tokens: int = Field(default=1536, ge=128, le=16384)
    verification_max_output_tokens: int = Field(default=1536, ge=128, le=16384)
    reporting_max_output_tokens: int = Field(default=3072, ge=128, le=16384)
    max_plan_tasks: int = Field(default=15, ge=1, le=100)

    max_agent_steps: int = Field(default=30, ge=1, le=500)
    max_correction_attempts: int = Field(default=3, ge=0, le=20)
    max_mission_tasks: int = Field(default=15, ge=1, le=100)
    max_mission_steps: int = Field(default=60, ge=1, le=500)
    max_mission_agent_calls: int = Field(default=20, ge=1, le=100)
    max_mission_generation_requests: int = Field(default=30, ge=1, le=200)
    max_mission_total_tokens: int = Field(default=50000, ge=1, le=1_000_000)
    mission_timeout_seconds: int = Field(default=900, ge=1, le=3600)
    max_mission_tool_calls: int = Field(default=30, ge=1, le=100)
    max_task_tool_calls: int = Field(default=8, ge=1, le=100)
    max_agent_tool_iterations: int = Field(default=8, ge=1, le=100)
    max_mission_tool_attempts: int = Field(default=60, ge=1, le=500)
    max_task_tool_attempts: int = Field(default=16, ge=1, le=500)
    max_tool_execution_seconds: int = Field(default=60, ge=1, le=600)
    max_input_file_size_mb: int = Field(default=20, ge=1, le=100)
    max_mission_input_files: int = Field(default=10, ge=1, le=100)
    max_mission_input_size_mb: int = Field(default=100, ge=1, le=1000)
    max_csv_rows: int = Field(default=100000, ge=1, le=1_000_000)
    max_csv_columns: int = Field(default=100, ge=1, le=1000)
    max_pdf_pages: int = Field(default=100, ge=1, le=1000)
    max_text_extract_chars: int = Field(default=30000, ge=1, le=1_000_000)
    max_artifact_size_mb: int = Field(default=20, ge=1, le=100)
    max_mission_artifacts: int = Field(default=20, ge=1, le=100)
    max_mission_output_size_mb: int = Field(default=100, ge=1, le=1000)
    max_tool_result_items: int = Field(default=500, ge=1, le=1000)
    max_tool_argument_bytes: int = Field(default=65536, ge=1, le=1_000_000)
    max_tool_result_bytes: int = Field(default=262144, ge=1, le=10_000_000)
    max_chart_data_points: int = Field(default=1000, ge=1, le=10000)
    database_url: str = "sqlite:///./orchestra.db"
    log_level: str = "INFO"

    @model_validator(mode="after")
    def validate_resource_relationships(self):
        if self.max_mission_input_size_mb < self.max_input_file_size_mb: raise ValueError("MAX_MISSION_INPUT_SIZE_MB must cover one input file")
        if self.max_mission_output_size_mb < self.max_artifact_size_mb: raise ValueError("MAX_MISSION_OUTPUT_SIZE_MB must cover one artifact")
        if self.max_mission_tool_attempts < self.max_mission_tool_calls: raise ValueError("MAX_MISSION_TOOL_ATTEMPTS must be at least MAX_MISSION_TOOL_CALLS")
        if self.max_task_tool_attempts < self.max_task_tool_calls: raise ValueError("MAX_TASK_TOOL_ATTEMPTS must be at least MAX_TASK_TOOL_CALLS")
        return self

    @field_validator("llm_provider")
    @classmethod
    def validate_llm_provider(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"openrouter", "ollama"}:
            raise ValueError("LLM_PROVIDER must be openrouter or ollama")
        return normalized

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_base_url(cls, value: HttpUrl) -> HttpUrl:
        if value.host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("OLLAMA_BASE_URL must use a loopback host")
        return value

    @field_validator("ollama_model")
    @classmethod
    def validate_ollama_model(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or "/" in normalized or normalized.endswith(":free"):
            raise ValueError("OLLAMA_MODEL must be a local Ollama model identifier")
        return normalized

    @field_validator("ollama_structured_output_mode")
    @classmethod
    def validate_ollama_mode(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"prompt_json", "json_object", "json_schema"}:
            raise ValueError("OLLAMA_STRUCTURED_OUTPUT_MODE must be prompt_json, json_object, or json_schema")
        return normalized

    @field_validator("openrouter_api_key", mode="before")
    @classmethod
    def normalize_api_key(cls, value: str | None) -> str | None:
        """Treat blank environment values as absent credentials."""
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("llm_structured_output_mode")
    @classmethod
    def validate_structured_output_mode(cls, value: str) -> str:
        normalized = value.lower().strip()
        aliases = {"json": "prompt_json", "native": "json_object"}
        normalized = aliases.get(normalized, normalized)
        if normalized not in {"auto", "prompt_json", "json_object", "json_schema"}:
            raise ValueError("LLM_STRUCTURED_OUTPUT_MODE must be auto, prompt_json, json_object, or json_schema")
        return normalized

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
    def default_model(self) -> str:
        return self.ollama_model if self.llm_provider == "ollama" else self.llm_model

    @property
    def is_llm_configured(self) -> bool:
        if self.llm_provider == "ollama":
            return bool(self.ollama_model.strip())
        return self.openrouter_api_key is not None and bool(self.llm_model.strip())


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance; clear cache in tests after env changes."""
    return Settings()

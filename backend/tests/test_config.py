from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import BACKEND_DIR, Settings


def test_settings_load_defaults_and_resolve_project_storage() -> None:
    settings = Settings(llm_provider="openrouter", openrouter_api_key=None)

    assert settings.app_name == "ORCHESTRA"
    assert settings.app_version == "0.1.0"
    assert settings.is_llm_configured is False
    assert settings.uploads_dir == BACKEND_DIR.parent / "storage" / "uploads"


def test_blank_api_key_is_treated_as_missing() -> None:
    assert Settings(openrouter_api_key="   ").openrouter_api_key is None


def test_invalid_configuration_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(port=0)
    with pytest.raises(ValidationError):
        Settings(log_level="VERBOSE")
    with pytest.raises(ValidationError, match="loopback"):
        Settings(llm_provider="ollama", ollama_base_url="http://192.168.1.10:11434")

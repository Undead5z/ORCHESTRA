import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.llm import LLMClient, LLMResponseError
from app.core.providers.ollama import OllamaProvider
from app.schemas.verification import CriticOutput


class FakeHttpClient:
    def __init__(self, response: httpx.Response | Exception) -> None:
        self.response = response
        self.payload = None

    def post(self, _url: str, json: dict):
        self.payload = json
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def get(self, _url: str, timeout: float):
        return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})


def ollama_settings(**values: object) -> Settings:
    defaults: dict[str, object] = {"llm_provider": "ollama", "ollama_model": "qwen2.5:7b", "llm_max_retries": 0}
    defaults.update(values)
    return Settings(**defaults)


def test_compact_schema_keeps_fields_named_description() -> None:
    schema = LLMClient._compact_schema(CriticOutput.model_json_schema())
    issue_schema = schema["$defs"]["ReviewIssue"]
    assert "description" in issue_schema["properties"]


def test_ollama_provider_normalizes_native_response_and_schema_request() -> None:
    payload = {"model": "qwen2.5:7b", "message": {"content": '{"ok":true}'}, "done": True, "done_reason": "stop", "prompt_eval_count": 4, "eval_count": 5, "total_duration": 2_000_000_000, "load_duration": 500_000_000, "eval_duration": 1_000_000_000}
    fake = FakeHttpClient(httpx.Response(200, json=payload))
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", timeout_seconds=30, context_length=4096, keep_alive="10m", client=fake)
    result = provider.complete(model="qwen2.5:7b", messages=[{"role": "user", "content": "x"}], temperature=0.1, max_tokens=128, response_format={"type": "ollama_json_schema", "schema": {"type": "object"}})
    assert result.total_tokens == 9
    assert result.duration_seconds == 2
    assert fake.payload["format"] == {"type": "object"}
    assert fake.payload["options"]["num_ctx"] == 4096


def test_ollama_client_uses_local_provider_without_openrouter_key(monkeypatch: pytest.MonkeyPatch) -> None:
    class Provider:
        def complete(self, **_: object):
            from app.core.providers.base import ProviderResponse
            return ProviderResponse("ollama", "qwen2.5:7b", "qwen2.5:7b", "local answer", "stop", 2, 3, 5, 0.1)
        def status(self, _model: str):
            return "local_model_available", True, "available"
    client = LLMClient(ollama_settings())
    monkeypatch.setattr(client, "_get_ollama_provider", lambda: Provider())
    response = client.complete(system_message="s", user_message="u")
    assert response.provider == "ollama"
    assert response.total_tokens == 5


def test_ollama_rejects_cloud_model_and_empty_content(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError, match="local Ollama"):
        ollama_settings(ollama_model="openrouter/free")
    class EmptyProvider:
        def complete(self, **_: object):
            from app.core.providers.base import ProviderResponse
            return ProviderResponse("ollama", "qwen2.5:7b", "qwen2.5:7b", None, "stop", 1, 1, 2, 0.1)
    client = LLMClient(ollama_settings())
    monkeypatch.setattr(client, "_get_ollama_provider", lambda: EmptyProvider())
    with pytest.raises(LLMResponseError, match="empty"):
        client.complete(system_message="s", user_message="u")

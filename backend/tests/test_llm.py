from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from pydantic import BaseModel
from openai import APIConnectionError, APITimeoutError, AuthenticationError, RateLimitError

from app.core.config import Settings
from app.core.llm import (
    LLMAuthenticationError,
    LLMClient,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMRequestBudgetError,
    LLMResponseError,
    LLMStructuredOutputError,
    LLMTimeoutError,
)


def completion(content: str | None = "ORCHESTRA coordinates work.") -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        model="provider/model",
        usage=SimpleNamespace(prompt_tokens=5, completion_tokens=7, total_tokens=12),
    )


def mock_client(*outcomes: object) -> Mock:
    create = Mock(side_effect=list(outcomes))
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def configured_settings(**kwargs: object) -> Settings:
    values: dict[str, object] = {
        "llm_provider": "openrouter",
        "openrouter_api_key": "test-secret-value",
        "llm_model": "test/model",
        "llm_max_retries": 1,
    }
    values.update(kwargs)
    return Settings(**values)


def request() -> httpx.Request:
    return httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")


def response(status_code: int) -> httpx.Response:
    return httpx.Response(status_code, request=request())


def test_missing_api_key_is_a_clear_configuration_error() -> None:
    with pytest.raises(LLMConfigurationError):
        LLMClient(Settings(llm_provider="openrouter", openrouter_api_key=None)).complete(system_message="system", user_message="user")


def test_successful_mocked_response_includes_metadata() -> None:
    client = mock_client(completion())
    llm = LLMClient(configured_settings(), client=client)

    result = llm.complete(system_message="system", user_message="user", model="override/model")

    assert result.content == "ORCHESTRA coordinates work."
    assert result.model == "provider/model"
    assert result.total_tokens == 12
    assert llm.is_verified is True
    assert client.chat.completions.create.call_args.kwargs["model"] == "override/model"


def test_empty_response_is_rejected() -> None:
    llm = LLMClient(configured_settings(), client=mock_client(completion("  ")))

    with pytest.raises(LLMResponseError, match="empty"):
        llm.complete(system_message="system", user_message="user")


def test_authentication_error_is_not_retried_or_logged_with_secret(caplog: pytest.LogCaptureFixture) -> None:
    secret = "test-secret-value"
    error = AuthenticationError("bad key", response=response(401), body={})
    client = mock_client(error)
    llm = LLMClient(configured_settings(), client=client)

    with pytest.raises(LLMAuthenticationError):
        llm.complete(system_message="system", user_message="user")

    assert client.chat.completions.create.call_count == 1
    assert secret not in caplog.text


def test_rate_limit_retries_only_to_configured_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    error = RateLimitError("limited", response=response(429), body={})
    client = mock_client(error, error)
    llm = LLMClient(configured_settings(llm_max_retries=1), client=client)
    monkeypatch.setattr(llm, "_backoff", lambda *_: None)

    with pytest.raises(LLMRateLimitError):
        llm.complete(system_message="system", user_message="user")

    assert client.chat.completions.create.call_count == 2


def test_timeout_retries_only_to_configured_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    error = APITimeoutError(request=request())
    client = mock_client(error, error)
    llm = LLMClient(configured_settings(llm_max_retries=1), client=client)
    monkeypatch.setattr(llm, "_backoff", lambda *_: None)

    with pytest.raises(LLMTimeoutError):
        llm.complete(system_message="system", user_message="user")

    assert client.chat.completions.create.call_count == 2


def test_connection_failure_retries_and_does_not_expose_secret(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    error = APIConnectionError(request=request())
    client = mock_client(error, error)
    llm = LLMClient(configured_settings(llm_max_retries=1), client=client)
    monkeypatch.setattr(llm, "_backoff", lambda *_: None)

    with pytest.raises(Exception, match="Could not connect"):
        llm.complete(system_message="system", user_message="user")

    assert client.chat.completions.create.call_count == 2
    assert "test-secret-value" not in caplog.text


class StructuredExample(BaseModel):
    answer: str


def test_structured_output_corrects_invalid_json_and_aggregates_usage() -> None:
    client = mock_client(completion("not json"), completion('{"answer":"valid"}'))
    llm = LLMClient(configured_settings(llm_structured_output_retries=1), client=client)
    result = llm.complete_structured(system_message="system", user_message="user", response_model=StructuredExample)
    assert result.value.answer == "valid"
    assert result.correction_attempts == 1
    assert result.total_tokens == 24


def test_structured_output_corrects_empty_provider_response() -> None:
    client = mock_client(completion(" "), completion('{"answer":"valid"}'))
    llm = LLMClient(configured_settings(llm_structured_output_retries=1), client=client)
    result = llm.complete_structured(system_message="system", user_message="user", response_model=StructuredExample)
    assert result.value.answer == "valid"
    assert result.correction_attempts == 1


def test_structured_output_rejects_malformed_response_after_limit() -> None:
    llm = LLMClient(configured_settings(llm_structured_output_retries=0), client=mock_client(completion("not json")))
    with pytest.raises(LLMStructuredOutputError, match="valid structured"):
        llm.complete_structured(system_message="system", user_message="user", response_model=StructuredExample)


def test_empty_reasoning_only_and_truncated_responses_preserve_diagnostics() -> None:
    usage = SimpleNamespace(prompt_tokens=4, completion_tokens=8, total_tokens=12, completion_tokens_details=SimpleNamespace(reasoning_tokens=8))
    reasoning_only = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None), finish_reason="stop")], model="provider/model", usage=usage, id="safe-id")
    llm = LLMClient(configured_settings(), client=mock_client(reasoning_only))
    with pytest.raises(LLMResponseError, match="empty final") as error:
        llm.complete(system_message="s", user_message="u")
    assert error.value.diagnostic.total_tokens == 12
    assert error.value.diagnostic.reasoning_tokens == 8
    truncated = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{'), finish_reason="length")], model="provider/model", usage=usage, id="safe-id")
    with pytest.raises(LLMResponseError, match="truncated"):
        LLMClient(configured_settings(), client=mock_client(truncated)).complete(system_message="s", user_message="u")


def test_missing_choices_and_request_budget_are_rejected() -> None:
    no_choices = SimpleNamespace(choices=[], model="provider/model", usage=SimpleNamespace(prompt_tokens=1, completion_tokens=0, total_tokens=1), id="safe-id")
    with pytest.raises(LLMResponseError, match="no response choices"):
        LLMClient(configured_settings(), client=mock_client(no_choices)).complete(system_message="s", user_message="u")
    client = mock_client(completion(), completion())
    llm = LLMClient(configured_settings(), client=client, request_budget=1)
    llm.complete(system_message="s", user_message="u")
    with pytest.raises(LLMRequestBudgetError):
        llm.complete(system_message="s", user_message="u")


def test_json_object_mode_sends_only_supported_response_format() -> None:
    client = mock_client(completion('{"answer":"ok"}'))
    llm = LLMClient(configured_settings(llm_structured_output_mode="json_object"), client=client)
    llm.complete_structured(system_message="s", user_message="u", response_model=StructuredExample, correction_attempts=0)
    assert client.chat.completions.create.call_args.kwargs["response_format"] == {"type": "json_object"}

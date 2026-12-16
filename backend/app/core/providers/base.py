"""Internal normalized provider contract; agents never use this directly."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ProviderResponse:
    provider: str
    requested_model: str
    actual_model: str | None
    content: str | None
    finish_reason: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    duration_seconds: float
    request_id: str | None = None
    reasoning_tokens: int | None = None
    load_duration_seconds: float | None = None
    generation_duration_seconds: float | None = None
    choice_count: int | None = None


class ProviderError(Exception):
    """Sanitized provider error with no raw response body."""

    def __init__(self, category: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.category = category
        self.retryable = retryable


class LLMProvider(Protocol):
    provider_id: str

    def complete(self, *, model: str, messages: list[dict[str, str]], temperature: float, max_tokens: int, response_format: dict[str, Any] | None) -> ProviderResponse: ...

    def status(self, model: str) -> tuple[str, bool, str]: ...

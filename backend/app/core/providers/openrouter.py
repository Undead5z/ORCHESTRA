"""OpenRouter adapter using the existing OpenAI-compatible SDK transport."""

from __future__ import annotations

import time
from typing import Any

from app.core.providers.base import ProviderResponse


class OpenRouterProvider:
    provider_id = "openrouter"

    def __init__(self, client: Any) -> None:
        self._client = client

    def complete(self, *, model: str, messages: list[dict[str, str]], temperature: float, max_tokens: int, response_format: dict[str, Any] | None) -> ProviderResponse:
        request: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            request["response_format"] = response_format
        started = time.perf_counter()
        completion = self._client.chat.completions.create(**request)
        choices = getattr(completion, "choices", None)
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None)
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") in {"text", "output_text"})
        usage = getattr(completion, "usage", None)
        return ProviderResponse(
            provider=self.provider_id,
            requested_model=model,
            actual_model=getattr(completion, "model", None) or model,
            content=content if isinstance(content, str) else None,
            finish_reason=getattr(choice, "finish_reason", None),
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            duration_seconds=time.perf_counter() - started,
            request_id=getattr(completion, "id", None),
            reasoning_tokens=getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", None),
            choice_count=len(choices) if isinstance(choices, list) else None,
        )

    def status(self, _model: str) -> tuple[str, bool, str]:
        return "configured_unverified", True, "OpenRouter is configured but unverified in this process."

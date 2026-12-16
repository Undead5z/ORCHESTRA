"""Native Ollama /api/chat provider, restricted to configured loopback endpoint."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.providers.base import ProviderError, ProviderResponse


class OllamaProvider:
    provider_id = "ollama"

    def __init__(self, *, base_url: str, timeout_seconds: float, context_length: int, keep_alive: str, client: httpx.Client | Any | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.context_length = context_length
        self.keep_alive = keep_alive
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def complete(self, *, model: str, messages: list[dict[str, str]], temperature: float, max_tokens: int, response_format: dict[str, Any] | None) -> ProviderResponse:
        started = time.perf_counter()
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": self.context_length, "num_predict": max_tokens},
            "keep_alive": self.keep_alive,
        }
        if response_format:
            kind = response_format.get("type")
            if kind == "ollama_json_object":
                payload["format"] = "json"
            elif kind == "ollama_json_schema":
                payload["format"] = response_format["schema"]
        try:
            response = self._client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout", "Ollama request timed out.", retryable=True) from exc
        except httpx.RequestError as exc:
            raise ProviderError("connection", "Could not connect to local Ollama server.", retryable=True) from exc
        if response.status_code == 404:
            raise ProviderError("model_missing", "Configured Ollama model is not available locally.")
        if response.status_code >= 500:
            raise ProviderError("server", "Ollama server returned an error.", retryable=True)
        if response.status_code >= 400:
            raise ProviderError("request", "Ollama rejected the request configuration.")
        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderError("malformed", "Ollama returned malformed JSON.") from exc
        if not isinstance(data, dict) or data.get("done") is not True:
            raise ProviderError("malformed", "Ollama returned an incomplete response.")
        message = data.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        prompt = data.get("prompt_eval_count")
        completion = data.get("eval_count")
        return ProviderResponse(
            provider=self.provider_id,
            requested_model=model,
            actual_model=data.get("model") or model,
            content=content if isinstance(content, str) else None,
            finish_reason=data.get("done_reason"),
            prompt_tokens=prompt if isinstance(prompt, int) else None,
            completion_tokens=completion if isinstance(completion, int) else None,
            total_tokens=prompt + completion if isinstance(prompt, int) and isinstance(completion, int) else None,
            duration_seconds=self._nanoseconds_to_seconds(data.get("total_duration"), time.perf_counter() - started),
            request_id=data.get("created_at"),
            load_duration_seconds=self._nanoseconds_to_seconds(data.get("load_duration"), None),
            generation_duration_seconds=self._nanoseconds_to_seconds(data.get("eval_duration"), None),
        )

    def status(self, model: str) -> tuple[str, bool, str]:
        try:
            response = self._client.get(f"{self.base_url}/api/tags", timeout=min(5, self.timeout_seconds))
            response.raise_for_status()
            models = response.json().get("models", [])
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            return "local_server_unavailable", False, "Ollama local server is unavailable."
        names = {item.get("name") for item in models if isinstance(item, dict)}
        if model not in names:
            return "local_model_missing", False, "Configured Ollama model is not installed locally."
        return "local_model_available", True, "Ollama local server and configured model are available."

    @staticmethod
    def _nanoseconds_to_seconds(value: Any, fallback: float | None) -> float | None:
        return value / 1_000_000_000 if isinstance(value, int) else fallback

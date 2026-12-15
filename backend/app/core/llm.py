"""Reusable OpenRouter client for future ORCHESTRA agents."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from openai import APIConnectionError, APIError, APITimeoutError, AuthenticationError, OpenAI, RateLimitError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Base error that is safe to show to API consumers."""


class LLMConfigurationError(LLMError):
    """Raised when no usable provider configuration is present."""


class LLMAuthenticationError(LLMError):
    """Raised after provider authentication is rejected."""


class LLMRateLimitError(LLMError):
    """Raised after bounded rate-limit retries are exhausted."""


class LLMConnectionError(LLMError):
    """Raised when the provider cannot be reached."""


class LLMTimeoutError(LLMError):
    """Raised when a provider request times out."""


class LLMResponseError(LLMError):
    """Raised for empty or malformed provider responses."""


@dataclass(frozen=True)
class LLMResponse:
    content: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    duration_seconds: float


class LLMClient:
    """A synchronous, retry-bounded OpenAI-compatible OpenRouter client."""

    def __init__(self, settings: Settings | None = None, client: OpenAI | Any | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self._verified = False

    @property
    def is_verified(self) -> bool:
        return self._verified

    def _get_client(self) -> OpenAI | Any:
        if not self.settings.openrouter_api_key:
            raise LLMConfigurationError(
                "OpenRouter is not configured. Set OPENROUTER_API_KEY in backend/.env."
            )
        if not self.settings.llm_model.strip():
            raise LLMConfigurationError("LLM_MODEL is not configured.")
        if self._client is None:
            self._client = OpenAI(
                api_key=self.settings.openrouter_api_key,
                base_url=str(self.settings.openrouter_base_url),
                timeout=self.settings.llm_timeout_seconds,
                max_retries=0,
            )
        return self._client

    def complete(
        self,
        *,
        system_message: str,
        user_message: str,
        model: str | None = None,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Create one chat completion with bounded application-level retries."""
        if not system_message.strip() or not user_message.strip():
            raise LLMResponseError("System and user messages must not be empty.")

        client = self._get_client()
        selected_model = model or self.settings.llm_model
        started = time.perf_counter()
        max_attempts = self.settings.llm_max_retries + 1

        for attempt in range(max_attempts):
            try:
                completion = client.chat.completions.create(
                    model=selected_model,
                    messages=[
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_message},
                    ],
                    temperature=temperature if temperature is not None else self.settings.llm_temperature,
                )
                response = self._parse_response(completion, selected_model, started)
                self._verified = True
                return response
            except AuthenticationError as exc:
                self._log_provider_failure("authentication")
                raise LLMAuthenticationError("OpenRouter rejected the configured API key.") from exc
            except RateLimitError as exc:
                if attempt == max_attempts - 1:
                    self._log_provider_failure("rate limit")
                    raise LLMRateLimitError("OpenRouter rate limit reached; retry later.") from exc
                self._backoff(attempt)
            except APITimeoutError as exc:
                if attempt == max_attempts - 1:
                    self._log_provider_failure("timeout")
                    raise LLMTimeoutError("OpenRouter request timed out.") from exc
                self._backoff(attempt)
            except APIConnectionError as exc:
                if attempt == max_attempts - 1:
                    self._log_provider_failure("connection")
                    raise LLMConnectionError("Could not connect to OpenRouter.") from exc
                self._backoff(attempt)
            except APIError as exc:
                if attempt == max_attempts - 1:
                    self._log_provider_failure("provider API")
                    raise LLMConnectionError("OpenRouter returned a transient API error.") from exc
                self._backoff(attempt)

        raise AssertionError("LLM retry loop exited unexpectedly")

    @staticmethod
    def _backoff(attempt: int) -> None:
        time.sleep(0.5 * (2**attempt))

    @staticmethod
    def _log_provider_failure(category: str) -> None:
        # Do not include provider exception strings: they can include request metadata.
        logger.warning("OpenRouter %s failure", category)

    @staticmethod
    def _parse_response(completion: Any, selected_model: str, started: float) -> LLMResponse:
        try:
            content = completion.choices[0].message.content
        except (AttributeError, IndexError, TypeError) as exc:
            raise LLMResponseError("OpenRouter returned a malformed response.") from exc

        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("OpenRouter returned an empty response.")

        usage = getattr(completion, "usage", None)
        return LLMResponse(
            content=content.strip(),
            model=getattr(completion, "model", None) or selected_model,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            duration_seconds=time.perf_counter() - started,
        )

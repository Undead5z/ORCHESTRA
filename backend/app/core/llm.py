"""OpenRouter transport and strict, diagnostic-safe structured response handling."""

from __future__ import annotations
from contextvars import ContextVar

import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from openai import APIConnectionError, APIError, APITimeoutError, AuthenticationError, OpenAI, RateLimitError
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.core.providers.base import ProviderError, ProviderResponse
from app.core.providers.ollama import OllamaProvider
from app.core.providers.openrouter import OpenRouterProvider

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LLMDiagnostic:
    """Sanitized provider metadata; never contains response text or credentials."""

    requested_model: str
    actual_model: str | None = None
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    reasoning_tokens: int | None = None
    choice_count: int | None = None
    content_state: str | None = None
    provider_request_id: str | None = None


class LLMError(Exception):
    def __init__(self, message: str, *, diagnostic: LLMDiagnostic | None = None) -> None:
        super().__init__(message)
        self.diagnostic = diagnostic


class LLMConfigurationError(LLMError):
    pass


class LLMAuthenticationError(LLMError):
    pass


class LLMRateLimitError(LLMError):
    pass


class LLMConnectionError(LLMError):
    pass


class LLMTimeoutError(LLMError):
    pass


class LLMResponseError(LLMError):
    pass


class LLMStructuredOutputError(LLMResponseError):
    """Raised only after bounded JSON/schema correction is exhausted."""


class LLMRequestBudgetError(LLMError):
    pass


@dataclass(frozen=True)
class LLMResponse:
    content: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    duration_seconds: float
    finish_reason: str | None = None
    reasoning_tokens: int | None = None
    provider_request_id: str | None = None
    provider: str = "openrouter"

    @property
    def diagnostic(self) -> LLMDiagnostic:
        return LLMDiagnostic(
            requested_model=self.model,
            actual_model=self.model,
            finish_reason=self.finish_reason,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
            total_tokens=self.total_tokens,
            reasoning_tokens=self.reasoning_tokens,
            content_state="present",
            provider_request_id=self.provider_request_id,
        )


@dataclass(frozen=True)
class StructuredLLMResponse(Generic[T]):
    value: T
    response: LLMResponse
    correction_attempts: int
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    duration_seconds: float


# Local to the active graph invocation, including retries and corrections.
request_meter = ContextVar("request_meter", default=None)


class LLMClient:
    """Synchronous OpenAI-compatible client with bounded transport and JSON retries."""

    def __init__(
        self, settings: Settings | None = None, client: OpenAI | Any | None = None, request_budget: int | None = None
    ) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self._verified = False
        self._ollama_provider: OllamaProvider | Any | None = None
        self._openrouter_provider: OpenRouterProvider | Any | None = None
        self._request_budget = request_budget
        self._requests_made = 0

    @property
    def requests_made(self) -> int:
        return self._requests_made

    def _consume_request_budget(self) -> None:
        if self._request_budget is not None and self._requests_made >= self._request_budget:
            raise LLMRequestBudgetError("Configured live generation request budget is exhausted.")
        if meter := request_meter.get():
            meter.start()
        self._requests_made += 1

    @property
    def is_verified(self) -> bool:
        return self._verified

    def _get_client(self) -> OpenAI | Any:
        if not self.settings.openrouter_api_key:
            raise LLMConfigurationError("OpenRouter is not configured. Set OPENROUTER_API_KEY in backend/.env.")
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
        max_output_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        """Make one logical request; only transient transport failures are retried."""
        if not system_message.strip() or not user_message.strip():
            raise LLMResponseError("System and user messages must not be empty.")
        selected_model = model or self.settings.default_model
        if self.settings.llm_provider == "ollama":
            return self._complete_ollama(
                system_message=system_message, user_message=user_message, model=selected_model,
                temperature=temperature, max_output_tokens=max_output_tokens, response_format=response_format,
            )
        provider = self._get_openrouter_provider()
        max_attempts = self.settings.llm_max_retries + 1
        for attempt in range(max_attempts):
            try:
                self._consume_request_budget()
                raw = provider.complete(
                    model=selected_model,
                    messages=[{"role": "system", "content": system_message}, {"role": "user", "content": user_message}],
                    temperature=temperature if temperature is not None else self.settings.llm_temperature,
                    max_tokens=max_output_tokens or self.settings.llm_max_output_tokens,
                    response_format=response_format,
                )
                if meter := request_meter.get(): meter.record(raw)
                response = self._parse_provider_response(raw)
                self._verified = True
                return response
            except AuthenticationError as exc:
                self._log_provider_failure("authentication")
                raise LLMAuthenticationError("OpenRouter rejected the configured API key.") from exc
            except RateLimitError as exc:
                if attempt == max_attempts - 1:
                    self._log_provider_failure("rate limit")
                    raise LLMRateLimitError("OpenRouter rate limit reached; retry later.") from exc
                self._backoff(attempt, self._retry_after_seconds(exc))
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

    def _get_openrouter_provider(self) -> OpenRouterProvider | Any:
        if self._openrouter_provider is None:
            self._openrouter_provider = OpenRouterProvider(self._get_client())
        return self._openrouter_provider

    @staticmethod
    def _parse_provider_response(raw: ProviderResponse) -> LLMResponse:
        diagnostic = LLMDiagnostic(
            requested_model=raw.requested_model, actual_model=raw.actual_model,
            finish_reason=raw.finish_reason, prompt_tokens=raw.prompt_tokens,
            completion_tokens=raw.completion_tokens, total_tokens=raw.total_tokens,
            reasoning_tokens=raw.reasoning_tokens, choice_count=raw.choice_count,
            provider_request_id=raw.request_id,
            content_state="present" if raw.content and raw.content.strip() else "empty",
        )
        if raw.choice_count == 0:
            raise LLMResponseError("OpenRouter returned no response choices.", diagnostic=diagnostic)
        if raw.finish_reason == "length":
            raise LLMResponseError(f"{raw.provider} response was truncated by the output limit.", diagnostic=diagnostic)
        if not raw.content or not raw.content.strip():
            raise LLMResponseError(f"{raw.provider} returned empty final content.", diagnostic=diagnostic)
        return LLMResponse(
            content=raw.content.strip(), model=raw.actual_model or raw.requested_model,
            prompt_tokens=raw.prompt_tokens, completion_tokens=raw.completion_tokens,
            total_tokens=raw.total_tokens, duration_seconds=raw.duration_seconds,
            finish_reason=raw.finish_reason, reasoning_tokens=raw.reasoning_tokens,
            provider_request_id=raw.request_id, provider=raw.provider,
        )

    def _get_ollama_provider(self) -> OllamaProvider | Any:
        if self._ollama_provider is None:
            self._ollama_provider = OllamaProvider(
                base_url=str(self.settings.ollama_base_url),
                timeout_seconds=self.settings.ollama_timeout_seconds,
                context_length=self.settings.ollama_context_length,
                keep_alive=self.settings.ollama_keep_alive,
            )
        return self._ollama_provider

    def _complete_ollama(
        self, *, system_message: str, user_message: str, model: str, temperature: float | None,
        max_output_tokens: int | None, response_format: dict[str, Any] | None,
    ) -> LLMResponse:
        if not model.strip() or "/" in model or model.endswith(":free"):
            raise LLMConfigurationError("OLLAMA_MODEL must be a local Ollama model identifier.")
        provider = self._get_ollama_provider()
        started = time.perf_counter()
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                self._consume_request_budget()
                raw: ProviderResponse = provider.complete(
                    model=model,
                    messages=[{"role": "system", "content": system_message}, {"role": "user", "content": user_message}],
                    temperature=temperature if temperature is not None else self.settings.llm_temperature,
                    max_tokens=max_output_tokens or self.settings.llm_max_output_tokens,
                    response_format=response_format,
                )
                if meter := request_meter.get(): meter.record(raw)
                diagnostic = LLMDiagnostic(
                    requested_model=model, actual_model=raw.actual_model, finish_reason=raw.finish_reason,
                    prompt_tokens=raw.prompt_tokens, completion_tokens=raw.completion_tokens,
                    total_tokens=raw.total_tokens, provider_request_id=raw.request_id,
                    content_state="present" if raw.content and raw.content.strip() else "empty",
                )
                if raw.finish_reason == "length":
                    raise LLMResponseError("Ollama response was truncated by the output limit.", diagnostic=diagnostic)
                if not raw.content or not raw.content.strip():
                    raise LLMResponseError("Ollama returned empty final content.", diagnostic=diagnostic)
                self._verified = True
                return LLMResponse(
                    content=raw.content.strip(), model=raw.actual_model or model,
                    prompt_tokens=raw.prompt_tokens, completion_tokens=raw.completion_tokens,
                    total_tokens=raw.total_tokens, duration_seconds=raw.duration_seconds or time.perf_counter() - started,
                    finish_reason=raw.finish_reason, provider_request_id=raw.request_id, provider="ollama",
                )
            except ProviderError as exc:
                if attempt == self.settings.llm_max_retries or not exc.retryable:
                    raise self._map_ollama_error(exc) from exc
                self._backoff(attempt)
        raise AssertionError("Ollama retry loop exited unexpectedly")

    @staticmethod
    def _map_ollama_error(error: ProviderError) -> LLMError:
        mapping = {
            "timeout": LLMTimeoutError,
            "connection": LLMConnectionError,
            "model_missing": LLMConfigurationError,
            "request": LLMConfigurationError,
            "malformed": LLMResponseError,
        }
        return mapping.get(error.category, LLMConnectionError)(str(error))

    def provider_status(self) -> tuple[str, bool, str]:
        """Lightweight cached-by-caller provider readiness; never generates text."""
        if self.settings.llm_provider == "ollama":
            return self._get_ollama_provider().status(self.settings.ollama_model)
        if not self.settings.openrouter_api_key:
            return "missing_api_key", False, "OPENROUTER_API_KEY is not configured."
        if not self.settings.llm_model.strip():
            return "configuration_incomplete", False, "LLM_MODEL is not configured."
        return ("verified" if self.is_verified else "configured_unverified", True,
                "OpenRouter connectivity was verified during this process." if self.is_verified else "OpenRouter is configured but unverified in this process.")

    def complete_structured(
        self,
        *,
        system_message: str,
        user_message: str,
        response_model: type[T],
        model: str | None = None,
        max_output_tokens: int | None = None,
        correction_attempts: int | None = None,
    ) -> StructuredLLMResponse[T]:
        """Prompt for JSON and strictly validate it without accepting hidden reasoning."""
        maximum_corrections = self.settings.llm_structured_output_retries if correction_attempts is None else correction_attempts
        schema = self._compact_schema(response_model.model_json_schema())
        instruction = "Return exactly one JSON object, with no Markdown or commentary, matching this schema: " + json.dumps(schema, separators=(",", ":"))
        prompt = f"{user_message}\n\n{instruction}"
        responses: list[LLMResponse] = []
        diagnostic: LLMDiagnostic | None = None
        last_error = "invalid structured response"
        response_format = self._structured_response_format(response_model, schema)
        for correction in range(maximum_corrections + 1):
            try:
                if meter := request_meter.get(): meter.correcting = bool(correction)
                response = self.complete(
                    system_message=system_message,
                    user_message=prompt,
                    model=model,
                    max_output_tokens=max_output_tokens,
                    response_format=response_format,
                )
                responses.append(response)
                diagnostic = response.diagnostic
                if response.finish_reason == "length":
                    last_error = "provider response was truncated"
                else:
                    value = response_model.model_validate_json(response.content)
                    return StructuredLLMResponse(
                        value=value,
                        response=response,
                        correction_attempts=correction,
                        prompt_tokens=self._sum_usage(responses, "prompt_tokens"),
                        completion_tokens=self._sum_usage(responses, "completion_tokens"),
                        total_tokens=self._sum_usage(responses, "total_tokens"),
                        duration_seconds=sum(item.duration_seconds for item in responses),
                    )
            except ValidationError as exc:
                last_error = "JSON did not validate against the required schema"
                if response_model.__name__ == "CitedReport":
                    issue = exc.errors(include_input=False, include_context=False)[0]
                    field = next(iter(issue["loc"]), None)
                    if issue["type"] == "report_contract":
                        last_error = issue["msg"]
                    elif field in response_model.model_fields:
                        last_error += " (check " + field + ")"
            except LLMResponseError as exc:
                last_error = str(exc)
                diagnostic = exc.diagnostic or diagnostic
            if correction < maximum_corrections:
                prompt = (
                    "The previous output was rejected: " + last_error + ". Return only corrected JSON.\n\n"
                    f"Original request:\n{user_message}\n\n{instruction}"
                )
        raise LLMStructuredOutputError(
            f"Provider did not produce valid structured output after {maximum_corrections + 1} attempt(s): {last_error}.",
            diagnostic=diagnostic,
        )

    def _structured_response_format(self, response_model: type[T], schema: dict[str, Any]) -> dict[str, Any] | None:
        if self.settings.llm_provider == "ollama":
            mode = self.settings.ollama_structured_output_mode
            if mode == "prompt_json":
                return None
            if mode == "json_object":
                return {"type": "ollama_json_object"}
            return {"type": "ollama_json_schema", "schema": schema}
        mode = self.settings.llm_structured_output_mode
        if mode in {"auto", "prompt_json"}:
            return None
        if mode == "json_object":
            return {"type": "json_object"}
        return {"type": "json_schema", "json_schema": {"name": response_model.__name__.lower(), "strict": True, "schema": schema}}

    @staticmethod
    def _compact_schema(value: Any, *, property_map: bool = False) -> Any:
        """Remove schema metadata without removing fields named ``description`` etc."""
        if isinstance(value, list):
            return [LLMClient._compact_schema(item) for item in value]
        if not isinstance(value, dict):
            return value
        compacted: dict[str, Any] = {}
        for key, item in value.items():
            # Keys inside a JSON Schema `properties` mapping are user field names,
            # not JSON Schema metadata. Dropping `description` there made nested
            # structured contracts impossible for every provider to satisfy.
            if not property_map and key in {"title", "description", "default"}:
                continue
            compacted[key] = LLMClient._compact_schema(item, property_map=(key == "properties"))
        return compacted

    @staticmethod
    def _sum_usage(responses: list[LLMResponse], field: str) -> int | None:
        values = [getattr(response, field) for response in responses]
        return sum(value for value in values if value is not None) if any(value is not None for value in values) else None

    @staticmethod
    def _retry_after_seconds(exc: RateLimitError) -> float | None:
        try:
            value = exc.response.headers.get("retry-after")
            return max(0.0, float(value)) if value else None
        except (AttributeError, TypeError, ValueError):
            return None

    @staticmethod
    def _backoff(attempt: int, retry_after: float | None = None) -> None:
        time.sleep(retry_after if retry_after is not None else 0.5 * (2**attempt))

    @staticmethod
    def _log_provider_failure(category: str) -> None:
        logger.warning("OpenRouter %s failure", category)

    @staticmethod
    def _parse_response(completion: Any, selected_model: str, started: float) -> LLMResponse:
        choices = getattr(completion, "choices", None)
        model = getattr(completion, "model", None) or selected_model
        usage = getattr(completion, "usage", None)
        diagnostic = LLMDiagnostic(
            requested_model=selected_model,
            actual_model=model,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            reasoning_tokens=getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", None),
            choice_count=len(choices) if isinstance(choices, list) else None,
            provider_request_id=getattr(completion, "id", None),
        )
        if not isinstance(choices, list) or not choices:
            raise LLMResponseError("OpenRouter returned no response choices.", diagnostic=diagnostic)
        choice = choices[0]
        finish_reason = getattr(choice, "finish_reason", None)
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None)
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") in {"text", "output_text"})
        state = "present" if isinstance(content, str) and content.strip() else "empty"
        diagnostic = LLMDiagnostic(**{**diagnostic.__dict__, "finish_reason": finish_reason, "content_state": state})
        if finish_reason == "length":
            raise LLMResponseError("OpenRouter response was truncated by the output limit.", diagnostic=diagnostic)
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("OpenRouter returned empty final content.", diagnostic=diagnostic)
        return LLMResponse(
            content=content.strip(), model=model, prompt_tokens=diagnostic.prompt_tokens,
            completion_tokens=diagnostic.completion_tokens, total_tokens=diagnostic.total_tokens,
            duration_seconds=time.perf_counter() - started, finish_reason=finish_reason,
            reasoning_tokens=diagnostic.reasoning_tokens, provider_request_id=diagnostic.provider_request_id,
        )

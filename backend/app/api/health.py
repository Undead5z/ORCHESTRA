"""Non-invasive application and provider-configuration health endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.config import Settings
from app.core.llm import LLMClient

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class LLMHealthResponse(BaseModel):
    status: str
    configured: bool
    verified: bool
    message: str


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _llm_client(request: Request) -> LLMClient:
    return request.app.state.llm_client


@router.get("", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    settings = _settings(request)
    return HealthResponse(status="healthy", service=settings.app_name, version=settings.app_version)


@router.get("/llm", response_model=LLMHealthResponse)
def llm_health(request: Request) -> LLMHealthResponse:
    settings = _settings(request)
    llm_client = _llm_client(request)
    if not settings.openrouter_api_key:
        return LLMHealthResponse(
            status="missing_api_key",
            configured=False,
            verified=False,
            message="OPENROUTER_API_KEY is not configured. Live AI operations are unavailable.",
        )
    if not settings.llm_model.strip():
        return LLMHealthResponse(
            status="configuration_incomplete",
            configured=False,
            verified=False,
            message="LLM_MODEL is not configured. Live AI operations are unavailable.",
        )
    if llm_client.is_verified:
        return LLMHealthResponse(
            status="verified",
            configured=True,
            verified=True,
            message="OpenRouter connectivity was verified during this application process.",
        )
    return LLMHealthResponse(
        status="configured_unverified",
        configured=True,
        verified=False,
        message="OpenRouter is configured but live connectivity has not been verified in this process.",
    )

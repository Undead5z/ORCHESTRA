"""Non-invasive application and selected-provider health endpoints."""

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
    provider: str
    model: str | None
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
    client = _llm_client(request)
    status, configured, message = client.provider_status()
    return LLMHealthResponse(
        status=status,
        configured=configured,
        verified=client.is_verified,
        provider=settings.llm_provider,
        model=settings.default_model or None,
        message=message,
    )

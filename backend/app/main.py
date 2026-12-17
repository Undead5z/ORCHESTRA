"""FastAPI application entry point for ORCHESTRA Phase 1."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.llm import LLMClient
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create an app instance; injectable settings keep tests isolated."""
    app_settings = settings or get_settings()
    configure_logging(app_settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        for directory in (
            app_settings.uploads_dir,
            app_settings.artifacts_dir,
            app_settings.missions_dir,
            app_settings.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        app.state.settings = app_settings
        app.state.llm_client = LLMClient(app_settings)
        logger.info("%s %s started in %s", app_settings.app_name, app_settings.app_version, app_settings.app_env)
        from app.api.missions import Runner, MissionService
        app.state.runner = Runner(MissionService(settings=app_settings))
        yield
        app.state.runner.pool.shutdown(wait=True)
        logger.info("%s stopped", app_settings.app_name)

    app = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description="ORCHESTRA multi-agent digital workforce foundation.",
        debug=app_settings.debug,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[app_settings.frontend_url, 'http://127.0.0.1:5173'],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
        logger.exception("Unhandled application error")
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    app.include_router(api_router)
    return app


app = create_app()

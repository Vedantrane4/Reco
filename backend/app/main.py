"""FastAPI application factory. Dependencies (clock, TMS transport, model) are injectable."""
from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.clock import Clock, SystemClock
from app.config import Settings, get_settings
from app.db import make_engine, make_sessionmaker, ping
from app.llm.fake import FakeModel, IntentModel
from app.observability import RequestIdMiddleware, configure_logging, install_error_handlers
from app.tms.fake import FakeTMS


@dataclass
class Services:
    settings: Settings
    clock: Clock
    tms_transport: httpx.AsyncBaseTransport
    model: IntentModel


def build_services(
    settings: Settings,
    clock: Clock | None = None,
    tms_transport: httpx.AsyncBaseTransport | None = None,
    model: IntentModel | None = None,
) -> Services:
    if settings.app_mode == "live":
        if clock is not None and not isinstance(clock, SystemClock):
            raise RuntimeError("live mode requires the server clock")
        if tms_transport is not None:
            raise RuntimeError("live mode must not inject a TMS transport")
    if tms_transport is None:
        tms_transport = FakeTMS().transport if settings.tms_provider == "fake" else httpx.AsyncHTTPTransport(retries=0)
    if model is None:
        if settings.model_provider != "fake":
            raise RuntimeError(f"model provider {settings.model_provider!r} is not implemented yet")
        model = FakeModel()
    return Services(settings=settings, clock=clock or SystemClock(), tms_transport=tms_transport, model=model)


def create_app(
    settings: Settings | None = None,
    *,
    clock: Clock | None = None,
    tms_transport: httpx.AsyncBaseTransport | None = None,
    model: IntentModel | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    services = build_services(settings, clock, tms_transport, model)
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(
        title="RecoverAI",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs" if settings.is_fake else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.is_fake else None,
    )
    app.state.services = services
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)

    install_error_handlers(app)
    if settings.allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.allowed_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
        )
    app.add_middleware(RequestIdMiddleware)

    @app.get("/api/health")
    async def health(request: Request) -> dict:
        """Liveness: the process is up and configuration is valid."""
        s: Settings = request.app.state.services.settings
        return {"status": "ok", "version": __version__, "mode": s.app_mode}

    @app.get("/api/health/ready")
    async def ready(request: Request) -> JSONResponse:
        """Readiness: the database answers."""
        db_ok = await ping(request.app.state.engine)
        return JSONResponse(
            status_code=200 if db_ok else 503,
            content={"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "unavailable"},
        )

    return app


def app_factory() -> FastAPI:
    """Entry point for ``uvicorn --factory app.main:app_factory``."""
    return create_app()

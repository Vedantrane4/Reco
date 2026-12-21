"""Composition root shared by the API, worker and CLIs."""
from __future__ import annotations

import asyncio
import os
import socket
from dataclasses import dataclass, field
from datetime import timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.clock import Clock, SystemClock
from app.config import Settings
from app.db import make_engine, make_sessionmaker
from app.ingest import IngestionService
from app.llm.fake import FakeModel, IntentModel
from app.models import Tenant
from app.operations import OperationPolicy, OperationService
from app.secrets import KeyResolver
from app.tms.client import RetryPolicy, TMSClient
from app.tms.fake import FakeTMS
from app.tms.ratelimit import DbRateLimiter, Sleeper


async def real_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


@dataclass
class Services:
    settings: Settings
    clock: Clock
    tms_transport: httpx.AsyncBaseTransport
    model: IntentModel
    engine: AsyncEngine
    sessionmaker: async_sessionmaker
    keys: KeyResolver
    sleeper: Sleeper = real_sleep
    retry: RetryPolicy = field(default_factory=RetryPolicy)
    limiter: DbRateLimiter = field(init=False)
    ingestion: IngestionService = field(init=False)

    worker_id: str = field(default_factory=lambda: f"{socket.gethostname()}-{os.getpid()}")
    operations: OperationService = field(init=False)

    def __post_init__(self) -> None:
        self.limiter = DbRateLimiter(self.sessionmaker, self.clock, self.sleeper)
        self.ingestion = IngestionService(self.sessionmaker, self.clock)
        self.operations = OperationService(
            self.sessionmaker, self.clock, self.tms_client, worker_id=self.worker_id,
            policy=OperationPolicy(lease=timedelta(seconds=self.settings.operation_lease_seconds)))

    def tms_client(self, tenant: Tenant) -> TMSClient:
        return self.tms_client_for_key(self.keys.resolve(tenant.key_ref))

    def tms_client_for_key(self, api_key: str) -> TMSClient:
        return TMSClient(
            base_url=self.settings.effective_tms_base_url, api_key=api_key, transport=self.tms_transport,
            limiter=self.limiter, clock=self.clock, sleeper=self.sleeper,
            timeout=self.settings.tms_timeout_seconds, retry=self.retry,
            allow_local_fake=self.settings.tms_provider == "fake_http",
        )


def build_services(
    settings: Settings,
    clock: Clock | None = None,
    tms_transport: httpx.AsyncBaseTransport | None = None,
    model: IntentModel | None = None,
    *,
    keys: KeyResolver | None = None,
    sleeper: Sleeper | None = None,
    engine: AsyncEngine | None = None,
    retry: RetryPolicy | None = None,
) -> Services:
    if settings.app_mode == "live":
        if clock is not None and not isinstance(clock, SystemClock):
            raise RuntimeError("live mode requires the server clock")
        if tms_transport is not None:
            raise RuntimeError("live mode must not inject a TMS transport")
    if tms_transport is None:
        tms_transport = (FakeTMS(clock=clock).transport if settings.tms_provider == "fake"
                         else httpx.AsyncHTTPTransport(retries=0))  # http and fake_http use real HTTP
    if model is None:
        if settings.model_provider != "fake":
            raise RuntimeError(f"model provider {settings.model_provider!r} is not implemented yet")
        model = FakeModel()
    engine = engine or make_engine(settings.database_url)
    return Services(
        settings=settings, clock=clock or SystemClock(), tms_transport=tms_transport, model=model,
        engine=engine, sessionmaker=make_sessionmaker(engine), keys=keys or KeyResolver.from_environment(),
        sleeper=sleeper or real_sleep, retry=retry or RetryPolicy(),
    )

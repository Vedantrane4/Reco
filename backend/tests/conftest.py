from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.clock import IST, FakeClock
from app.config import Settings
from app.main import create_app

# Tests must never inherit a developer's live configuration.
for _name in list(os.environ):
    if _name.upper() in {
        "APP_MODE", "DATABASE_URL", "TMS_PROVIDER", "TMS_BASE_URL", "MODEL_PROVIDER",
        "MODEL_API_KEY", "SESSION_SECRET", "ALLOWED_ORIGINS", "ENABLE_EVAL_ENDPOINTS",
    }:
        os.environ.pop(_name)


@pytest.fixture
def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def fake_settings(sqlite_url: str) -> Settings:
    return Settings(app_mode="fake", database_url=sqlite_url)


@pytest.fixture
def fake_clock() -> FakeClock:
    # Replay fixture time from the playbook: Monday 21 December 2026, 10:00 IST.
    return FakeClock(datetime(2026, 12, 21, 10, 0, tzinfo=IST))


@pytest.fixture
def client(fake_settings: Settings, fake_clock: FakeClock) -> TestClient:
    app = create_app(fake_settings, clock=fake_clock)
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

from __future__ import annotations

import logging

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.config import Settings
from app.main import create_app


def test_health_returns_200_in_fake_mode(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "version": "0.1.0", "mode": "fake"}


def test_ready_checks_database(client: TestClient) -> None:
    r = client.get("/api/health/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


def test_ready_reports_unavailable_database() -> None:
    settings = Settings(app_mode="fake", database_url="sqlite+aiosqlite:////nonexistent-dir/x/y.db")
    with TestClient(create_app(settings), raise_server_exceptions=False) as c:
        r = c.get("/api/health/ready")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "database": "unavailable"}


def test_request_id_generated_and_echoed(client: TestClient) -> None:
    r = client.get("/api/health")
    generated = r.headers["x-request-id"]
    assert len(generated) == 32
    r2 = client.get("/api/health", headers={"X-Request-ID": "abc12345-trace"})
    assert r2.headers["x-request-id"] == "abc12345-trace"


def test_unsafe_inbound_request_id_replaced(client: TestClient) -> None:
    r = client.get("/api/health", headers={"X-Request-ID": "bad id\r\nx: injected"})
    assert r.headers["x-request-id"] != "bad id\r\nx: injected"
    assert len(r.headers["x-request-id"]) == 32


def test_unhandled_error_is_safe(fake_settings: Settings, caplog) -> None:
    app = create_app(fake_settings)
    canary = "CANARY-9876543210-Flat 8 Lake Road"

    @app.get("/api/_boom")
    async def boom() -> None:
        raise RuntimeError(canary)

    logging.getLogger("recoverai").propagate = True
    with caplog.at_level(logging.ERROR, logger="recoverai"):
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.get("/api/_boom", headers={"X-Request-ID": "req-boom-0001"})
    assert r.status_code == 500
    body = r.json()
    assert body == {"error": {"code": "internal_error", "message": "An internal error occurred.",
                              "request_id": "req-boom-0001"}}
    assert r.headers["x-request-id"] == "req-boom-0001"
    assert canary not in r.text
    assert "Traceback" not in r.text
    assert canary not in caplog.text
    assert "RuntimeError" in caplog.text


class _PinBody(BaseModel):
    pincode: int


def test_validation_error_does_not_echo_input(fake_settings: Settings) -> None:
    app = create_app(fake_settings)

    @app.post("/api/_echo")
    async def echo(body: _PinBody) -> dict:
        return {}

    with TestClient(app) as c:
        r = c.post("/api/_echo", json={"pincode": "CANARY-PHONE-9999999999"})
    assert r.status_code == 422
    assert "CANARY" not in r.text
    assert r.json()["error"]["fields"] == ["body.pincode"]


def test_unknown_route_is_json_404(client: TestClient) -> None:
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "http_error"
    assert "x-request-id" in r.headers


def test_docs_disabled_in_live_mode() -> None:
    settings = Settings(
        app_mode="live", tms_provider="http", database_url="postgresql+asyncpg://u:p@localhost:1/db",
        session_secret="x" * 40, allowed_origins="https://app.example.com",
    )
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/docs").status_code == 404
        assert c.get("/api/health").json()["mode"] == "live"

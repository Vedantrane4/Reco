"""In-process fake TMS for CI and offline replay.

Exposed as an ``httpx.MockTransport`` so the real HTTP client code path is exercised
without network access. It records every request (method, path, idempotency key,
JSON body) so tests can assert remote side effects. P0 provides the skeleton routes;
P1 adds fault injection (missing pages, throttling, 5xx, lost write responses).

Data is synthetic only. Never seed it from the private pilot pack.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class RecordedCall:
    method: str
    path: str
    query: dict[str, str]
    idempotency_key: str | None
    body: Any
    tenant_key_fingerprint: str


@dataclass
class FakeTenant:
    ndrs: list[dict[str, Any]] = field(default_factory=list)
    shipments: dict[str, dict[str, Any]] = field(default_factory=dict)


_WRITE_SUFFIXES = {"reattempt", "address", "payment-mode", "rto", "opt-out"}


class FakeTMS:
    def __init__(self, serviceable_pincodes: set[str] | None = None, per_page_max: int = 50) -> None:
        self.tenants: dict[str, FakeTenant] = {}
        self.serviceable_pincodes = set(serviceable_pincodes or ())
        self.per_page_max = per_page_max
        self.calls: list[RecordedCall] = []

    # ---- setup helpers (test-only) -------------------------------------------------
    def tenant(self, api_key: str) -> FakeTenant:
        return self.tenants.setdefault(api_key, FakeTenant())

    def writes(self) -> list[RecordedCall]:
        return [c for c in self.calls if c.method == "POST"]

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    # ---- request handling ----------------------------------------------------------
    def _handle(self, request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("authorization", "")
        key = auth[7:] if auth.startswith("Bearer ") else ""
        body: Any = None
        if request.content:
            try:
                body = json.loads(request.content)
            except ValueError:
                return _error(400, "invalid_json")
        self.calls.append(
            RecordedCall(
                method=request.method,
                path=request.url.path,
                query=dict(request.url.params),
                idempotency_key=request.headers.get("idempotency-key"),
                body=body,
                tenant_key_fingerprint=_fingerprint(key),
            )
        )
        if key not in self.tenants:
            return _error(401, "unauthorized")
        tenant = self.tenants[key]
        path = request.url.path

        if request.method == "GET" and path == "/v1/ndr":
            return self._list_ndr(tenant, request)
        if m := re.fullmatch(r"/v1/pincodes/([^/]+)", path):
            pin = m.group(1)
            if not re.fullmatch(r"[0-9]{6}", pin):
                return _error(422, "invalid_pincode")
            return httpx.Response(200, json={"pincode": pin, "serviceable": pin in self.serviceable_pincodes})
        if m := re.fullmatch(r"/v1/shipments/([^/]+)", path):
            shipment = tenant.shipments.get(m.group(1))
            if request.method != "GET":
                return _error(405, "method_not_allowed")
            return httpx.Response(200, json=shipment) if shipment else _error(404, "not_found")
        if (m := re.fullmatch(r"/v1/shipments/([^/]+)/([a-z\-]+)", path)) and request.method == "POST":
            awb, action = m.groups()
            if action not in _WRITE_SUFFIXES:
                return _error(404, "not_found")
            shipment = tenant.shipments.get(awb)
            if shipment is None:
                return _error(404, "not_found")
            shipment.setdefault("timeline", []).append({"event": action, "payload": body})
            return httpx.Response(200, json={"awb": awb, "action": action, "status": "accepted"})
        return _error(404, "not_found")

    def _list_ndr(self, tenant: FakeTenant, request: httpx.Request) -> httpx.Response:
        params = request.url.params
        status = params.get("status", "open")
        try:
            page = max(1, int(params.get("page", "1")))
            per_page = min(self.per_page_max, max(1, int(params.get("per_page", "50"))))
        except ValueError:
            return _error(422, "invalid_paging")
        rows = [n for n in tenant.ndrs if n.get("status", "open") == status]
        if awb := params.get("awb"):
            rows = [n for n in rows if n.get("awb") == awb]
        start = (page - 1) * per_page
        chunk = rows[start : start + per_page]
        next_page = page + 1 if start + per_page < len(rows) else None
        return httpx.Response(200, json={"data": chunk, "page": page, "next_page": next_page})


def _error(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"error": code})


def _fingerprint(key: str) -> str:
    import hashlib

    return hashlib.sha256(key.encode()).hexdigest()[:12] if key else "anonymous"

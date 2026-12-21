"""Controllable in-process fake TMS for CI, fault tests and offline replay.

Exposed as an ``httpx.MockTransport`` so the real client code path runs without network.
Response shapes follow the sandbox (confirmed 2026-12-21, see docs/tms-contract.md).

Fault controls (test-only):
* ``add_fault(Fault(...))``: return a status (e.g. 500, 429 + Retry-After) or raise a
  transport error for matching requests, a bounded number of times.
* ``Fault(..., commit_then_drop=True)``: apply a write, then drop the response
  (the lost-response case).
* ``next_page_override``: force a repeated or backwards ``next_page``.
* ``enforce_rate_limit``: answer 429 if a key exceeds 30 requests in a rolling 60 s.
* Server-side idempotency: same key + same body replays the first response with no new
  effect; same key + different body returns 422 (assumed; confirm in P2).

Data is synthetic only. Never seed it from the private pilot pack.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable

import httpx

from app.clock import Clock, SystemClock


@dataclass
class RecordedCall:
    method: str
    path: str
    query: dict[str, str]
    idempotency_key: str | None
    body: Any
    tenant_key_fingerprint: str
    at: datetime
    outcome: str = "ok"


@dataclass
class Fault:
    method: str = "GET"
    path: str | re.Pattern = ""
    query: dict[str, str] = field(default_factory=dict)
    status: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    raise_error: type[Exception] | None = None
    commit_then_drop: bool = False
    times: int = 1

    def matches(self, request: httpx.Request) -> bool:
        if self.times <= 0 or request.method != self.method:
            return False
        path = request.url.path
        ok = bool(self.path.fullmatch(path)) if isinstance(self.path, re.Pattern) else (not self.path or self.path == path)
        return ok and all(request.url.params.get(k) == v for k, v in self.query.items())


@dataclass
class FakeTenant:
    ndrs: list[dict[str, Any]] = field(default_factory=list)
    shipments: dict[str, dict[str, Any]] = field(default_factory=dict)
    idempotency: dict[str, tuple[str, int, Any]] = field(default_factory=dict)
    webhooks: list[str] = field(default_factory=list)


_WRITE_SUFFIXES = {"reattempt", "address", "payment-mode", "rto", "opt-out"}
_EVENT_NAMES = {  # assumed timeline event names for writes; confirm in P2
    "reattempt": "REATTEMPT_SCHEDULED", "address": "ADDRESS_UPDATED", "payment-mode": "PAYMENT_MODE_CHANGED",
    "rto": "RTO_INITIATED", "opt-out": "OPTED_OUT",
}


class FakeTMS:
    def __init__(self, *, clock: Clock | None = None, serviceable_pincodes: set[str] | None = None,
                 per_page_max: int = 50, enforce_rate_limit: bool = False) -> None:
        self.clock = clock or SystemClock()
        self.tenants: dict[str, FakeTenant] = {}
        self.serviceable_pincodes = set(serviceable_pincodes or ())
        self.per_page_max = per_page_max
        self.enforce_rate_limit = enforce_rate_limit
        self.calls: list[RecordedCall] = []
        self.faults: list[Fault] = []
        self.next_page_override: Callable[[int, int | None], int | None] | None = None
        self.on_list_page: Callable[[str, int], None] | None = None

    # ---- setup helpers (test-only) -------------------------------------------------
    def tenant(self, api_key: str) -> FakeTenant:
        return self.tenants.setdefault(api_key, FakeTenant())

    def add_fault(self, fault: Fault) -> Fault:
        self.faults.append(fault)
        return fault

    def writes(self, outcome: str | None = None) -> list[RecordedCall]:
        return [c for c in self.calls if c.method == "POST" and (outcome is None or c.outcome == outcome)]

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
                return _error(400, "INVALID_JSON")
        call = RecordedCall(request.method, request.url.path, dict(request.url.params),
                            request.headers.get("idempotency-key"), body, _fingerprint(key), self.clock.now())
        self.calls.append(call)

        if self.enforce_rate_limit and key:
            window_start = call.at - timedelta(seconds=60)
            recent = [c for c in self.calls if c.tenant_key_fingerprint == call.tenant_key_fingerprint
                      and c.at > window_start and c.outcome != "throttled"]
            if len(recent) > 30:
                call.outcome = "throttled"
                return httpx.Response(429, headers={"Retry-After": "60"}, json={"error": {"code": "RATE_LIMITED"}})

        fault = next((f for f in self.faults if f.matches(request)), None)
        if fault and not fault.commit_then_drop:
            fault.times -= 1
            call.outcome = "fault"
            if fault.raise_error is not None:
                raise fault.raise_error("injected fault", request=request)
            return httpx.Response(fault.status or 500, headers=fault.headers, json={"error": {"code": "INJECTED"}})

        if key not in self.tenants:
            call.outcome = "unauthorized"
            return _error(401, "UNAUTHORIZED")
        response = self._route(self.tenants[key], request, body, call)
        if fault and fault.commit_then_drop:
            fault.times -= 1
            call.outcome = "committed_then_dropped"
            raise httpx.ReadError("injected: response lost after commit", request=request)
        return response

    def _route(self, tenant: FakeTenant, request: httpx.Request, body: Any, call: RecordedCall) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path == "/v1/ndr":
            return self._list_ndr(tenant, request)
        if request.method == "GET" and (m := re.fullmatch(r"/v1/pincodes/([^/]+)", path)):
            pin = m.group(1)
            valid = bool(re.fullmatch(r"[0-9]{6}", pin))
            return httpx.Response(200, json={"pincode": pin, "valid": valid,
                                             "serviceable": valid and pin in self.serviceable_pincodes})
        if request.method == "GET" and (m := re.fullmatch(r"/v1/shipments/([^/]+)", path)):
            shipment = tenant.shipments.get(m.group(1))
            return httpx.Response(200, json=shipment) if shipment else _error(404, "NOT_FOUND")
        if request.method == "POST" and path == "/v1/webhooks":
            if not isinstance(body, dict) or not isinstance(body.get("url"), str):
                return _error(422, "INVALID_URL")
            tenant.webhooks.append(body["url"])
            return httpx.Response(201, json={"url": body["url"], "events": ["ndr.created"]})
        if request.method == "POST" and (m := re.fullmatch(r"/v1/shipments/([^/]+)/([a-z\-]+)", path)):
            return self._write(tenant, m.group(1), m.group(2), body, request, call)
        return _error(404, "NOT_FOUND")

    def _write(self, tenant: FakeTenant, awb: str, action: str, body: Any, request: httpx.Request,
               call: RecordedCall) -> httpx.Response:
        if action not in _WRITE_SUFFIXES:
            return _error(404, "NOT_FOUND")
        shipment = tenant.shipments.get(awb)
        if shipment is None:
            return _error(404, "NOT_FOUND")
        idem = request.headers.get("idempotency-key")
        digest = hashlib.sha256(request.content or b"").hexdigest()
        if idem and idem in tenant.idempotency:
            prev_digest, status, payload = tenant.idempotency[idem]
            call.outcome = "replayed"
            if prev_digest != digest:
                return _error(422, "IDEMPOTENCY_KEY_REUSED")
            return httpx.Response(status, json=payload)
        shipment.setdefault("timeline", []).append(
            {"at": self.clock.now().isoformat().replace("+00:00", "Z"), "event": _EVENT_NAMES[action],
             "detail": json.dumps(body, sort_keys=True)})
        if action == "reattempt":
            shipment["next_attempt"] = {"date": body.get("date"), "slot": body.get("slot")}
        elif action == "opt-out":
            shipment["opted_out"] = True
        elif action == "payment-mode":
            shipment["payment_mode"] = str(body.get("mode", "")).upper()
        elif action == "address":
            shipment["address"] = dict(body)
        call.outcome = "committed"
        payload = {"awb": awb, "action": action, "status": "accepted"}
        if idem:
            tenant.idempotency[idem] = (digest, 200, payload)
        return httpx.Response(200, json=payload)

    def _list_ndr(self, tenant: FakeTenant, request: httpx.Request) -> httpx.Response:
        params = request.url.params
        if awb := params.get("awb"):
            rows = [dict(n, status=n.get("status", "open")) for n in tenant.ndrs if n.get("awb") == awb]
            return httpx.Response(200, json={"data": rows, "page": 1, "per_page": len(rows), "total": len(rows),
                                             "next_page": None})
        status = params.get("status", "open")
        try:
            page = max(1, int(params.get("page", "1")))
            per_page = min(self.per_page_max, max(1, int(params.get("per_page", "50"))))
        except ValueError:
            return _error(422, "INVALID_PAGING")
        if self.on_list_page:
            self.on_list_page(status, page)
        rows = [{k: v for k, v in n.items() if k != "status"} for n in tenant.ndrs if n.get("status", "open") == status]
        start = (page - 1) * per_page
        chunk = rows[start : start + per_page]
        next_page = page + 1 if start + per_page < len(rows) else None
        if self.next_page_override:
            next_page = self.next_page_override(page, next_page)
        return httpx.Response(200, json={"data": chunk, "page": page, "per_page": per_page, "total": len(rows),
                                         "next_page": next_page})


def synthetic_ndr(i: int, *, awb: str | None = None, reason: str = "CUSTOMER_NOT_REACHABLE",
                  language: str | None = None, status: str = "open") -> dict[str, Any]:
    """Synthetic NDR in the sandbox shape. Names, phones and addresses are obvious fakes."""
    return {
        "ndr_id": f"NDR-SYN-{i:06d}", "awb": awb or f"SYNAWB{i:07d}", "brand": "SyntheticBrand",
        "reason_code": reason, "courier_remark": "synthetic remark", "attempt_no": 1,
        "attempted_at": "2026-12-21T04:00:00.000Z", "payment_mode": "COD", "cod_amount": 999,
        "customer": {"name": f"Synthetic Person {i}", "phone": "0000000000", "preferred_language": language},
        "address": {"line1": f"{i} Synthetic Street", "city": "Testcity", "pincode": "999999"},
        "items": [{"sku": "SKU-SYN", "name": "Thing", "qty": 1}], "status": status,
    }


def _error(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": code.replace("_", " ").lower()}})


def _fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:12] if key else "anonymous"

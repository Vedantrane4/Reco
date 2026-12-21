# TMS contract (confirmed against the sandbox, redacted)

Host: `https://d2fx6o52qv8n2b.cloudfront.net` (task statement). Captured 2026-12-21 with
`python -m app.cli.tms_setup inspect` against two private sandbox tenants. Values are replaced by
types; only non-personal enum values are shown. No customer value appears here.

## Root documentation (verbatim summary)

Auth `Authorization: Bearer <key>`. Key from `POST /v1/sandbox/tenants {"name"}`. Limit 30 requests
per minute per key (429 + Retry-After). "The service is flaky; retry 5xx." Writes accept an
`Idempotency-Key` header. Re-attempt dates: today to 3 days ahead (IST), not Sunday.

## Observed shapes

`POST /v1/sandbox/tenants` → 201
```
{"tenant_id": str, "api_key": str(40), "ndr_events": int}
```
A new tenant is seeded with 2,000 open NDRs.

`GET /v1/ndr?status=open&page=1&per_page=2` → 200
```
{"data": [{
   "ndr_id": str, "awb": str, "brand": "Wakefit", "reason_code": "CUSTOMER_NOT_REACHABLE",
   "courier_remark": str, "attempt_no": int, "attempted_at": "9999-99-99T99:99:99.999Z",
   "payment_mode": "COD", "cod_amount": int,
   "customer": {"name": str, "phone": str(10), "preferred_language": null | "hi" | ...},
   "address": {"line1": str, "city": str, "pincode": str(6)},
   "items": [{"sku": str, "name": str, "qty": int}]
 }],
 "page": 1, "per_page": 2, "total": 2000, "next_page": 2}
```
Paginated items have no `status` field. `status=closed` on a fresh tenant: `data: [], total: 0, next_page: null`.

`GET /v1/ndr?awb=<awb>` → 200, same envelope, items include `"status": "open"`. Another tenant's AWB
returns `data: []` (isolation confirmed live).

`GET /v1/shipments/{awb}` → 200
```
{"awb": str, "brand": str, "status": "NDR", "payment_mode": "COD", "cod_amount": int,
 "address": {"line1", "city", "pincode"}, "next_attempt": null, "opted_out": false,
 "timeline": [{"at": "9999-99-99T99:99:99.999Z", "event": "DELIVERY_FAILED", "detail": str}]}
```

`GET /v1/pincodes/{pin}` → 200 `{"pincode": str, "valid": bool, "serviceable": bool}`.
A 5-digit PIN returns 200 with `valid: false, serviceable: false` (not a 4xx).

Bad key → 401 `{"error": {"code": "UNAUTHORIZED", "message": str}}`.

`POST /v1/sandbox/ndr {"reason_code","language","customer_name"}` → 201 with one NDR object (same
fields as a list item). An `awb` field in the request is ignored, so two sandbox tenants cannot be
given the same AWB.

## Not yet confirmed (P2)

Write responses (`/reattempt`, `/address`, `/payment-mode`, `/rto`, `/opt-out`), timeline event names
after each write, accepted `rto.reason` values, Idempotency-Key replay semantics (same key with same
or different body), and `POST /v1/webhooks` response and `ndr.created` payload shape. The fake TMS
uses labelled assumptions for these.

## Observed reliability

Live polls (41–44 GET calls each) returned HTTP 500 on 2 and 5 calls respectively. All were retried
successfully within the budget. No 429 was received, because the client paces itself below the limit.

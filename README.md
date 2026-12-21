# RecoverAI

Multilingual NDR (failed-delivery) recovery agent and operations desk for the Dellivery pilot.
Specification: [docs/playbook.md](docs/playbook.md). Discovery note: [docs/discovery.md](docs/discovery.md).
Phase status and evidence: [PROGRESS.md](PROGRESS.md).

Current state: **P0 baseline + P1 TMS client and ingestion + P2 operation ledger (re-attempt).** Typed async TMS client with a shared
per-key rate budget, retries and terminal-error handling; deduplicated NDR ingestion (poll + webhook
hints) that opens one conversation per event; controllable fake TMS with fault injection; worker.
Confirmed re-attempts are written through a durable operation ledger with lost-response recovery.
No customer chat or evaluator routes yet (P3).

## TMS ingestion (P1)

| Piece | Path |
|---|---|
| Client (retries, Retry-After, write outcomes) | `backend/app/tms/client.py` |
| Shared rate budget (30 / rolling 60 s per key, 5 slots reserved for interactive) | `backend/app/tms/ratelimit.py` |
| Ingestion (upsert on tenant + ndr_id, one conversation per event, page guards) | `backend/app/ingest.py` |
| Fake TMS (sandbox shapes, faults, lost write responses, server dedup) | `backend/app/tms/fake.py` |
| Confirmed sandbox contract | `docs/tms-contract.md` |
| Worker | `backend/app/worker.py` (compose service `worker`) |

Live setup against the sandbox (explicit, never at app start). Keys go to the git-ignored `.env`
and are never printed:

```
cd backend
.venv/Scripts/python -m app.cli.tms_setup create-tenant --name <unique-name> --env-var TMS_KEY_DEMO
.venv/Scripts/python -m app.cli.tms_setup inspect --env-var TMS_KEY_DEMO          # redacted shapes
cd ..
docker compose up -d --force-recreate api worker                                 # reload .env
docker compose exec api python -m app.cli.tenants add --name sandbox-a --key-ref TMS_KEY_DEMO
docker compose exec -e TMS_PROVIDER=http api python -m app.worker --once         # one live poll
docker compose exec api python -m app.cli.tenants stats
```

The compose `worker` service polls every `POLL_INTERVAL_SECONDS` (default 300). It uses the fake
TMS unless `TMS_PROVIDER=http` is set in `.env`.

## Operation ledger (P2)

`backend/app/operations.py`. A confirmed proposal version becomes exactly one durable operation
(unique tenant + NDR + version) whose random UUID is the `Idempotency-Key`. The worker claims a
lease, re-checks STOP / takeover / consent, persists a pre-write shipment snapshot, then sends the
stored bytes. Uncertain outcomes (timeout, dropped response, 5xx) are reconciled against the
shipment timeline: a new matching `REATTEMPT_SCHEDULED` event proves success; no new event means a
resend with the same key (the TMS deduplicates); anyone else's new event goes to the desk. A
success reply is written only after verification. Expired leases are recovered on restart.

```
# Real restart test: fake TMS process + worker killed after commit + recovery worker
cd backend && .venv/Scripts/python -m pytest -q tests/test_restart.py
# Live sandbox demo (private tenant): correction, then a labelled client-side lost response
docker compose exec -e TMS_PROVIDER=http api python -m app.cli.ops reattempt --tenant sandbox-b --slot morning --correct-to afternoon
docker compose exec -e TMS_PROVIDER=http api python -m app.cli.ops reattempt --tenant sandbox-b --pick FUTURE_DELIVERY_REQUESTED --simulate-lost-response
# Fake TMS as an HTTP server for demos (fake mode only, 127.0.0.1)
.venv/Scripts/python -m app.tms.fake_server --port 9100   # then TMS_PROVIDER=fake_http TMS_FAKE_URL=http://127.0.0.1:9100
```

## Layout

| Path | Contents |
|---|---|
| `backend/app` | FastAPI app (`main.py` factory, `config.py`, `clock.py`, `observability.py`, `db.py`, `tms/`, `llm/`) |
| `backend/migrations` | Alembic migrations (async, PostgreSQL in compose, SQLite in unit tests) |
| `backend/tests` | Backend pytest suite (fake mode, no network, no paid services) |
| `frontend/src` | React + TypeScript + Tailwind (Vite), Vitest tests |
| `docs/` | Playbook, discovery note, scoring contract, redacted contract test plan |
| `tools/` | `audit.py` (pilot aggregate counts), `score.py` (scorer), `check_repo_hygiene.py` |
| `tests/` | Scorer self-tests and `challenges.csv` |
| `private/` | Pilot pack (git-ignored, never committed or indexed) |

## Quick start (Docker, fake mode)

A clean checkout needs no `.env`; compose falls back to fake-mode defaults.

```
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api pytest -q
```

| Service | URL | Notes |
|---|---|---|
| web (nginx, single origin) | http://127.0.0.1:8080 | Serves the UI and proxies `/api/*` to the API |
| api (FastAPI / uvicorn) | http://127.0.0.1:8000 | `/api/health`, `/api/health/ready`, `/api/docs` (fake mode only) |
| db (PostgreSQL 16) | not published | `docker compose exec db psql -U recoverai`; tests use `recoverai_test` |
| worker | none | NDR polling loop |

Ports bind to 127.0.0.1 only.

## Local development without Docker

```
cd backend
py -3.13 -m venv .venv            # or python3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # .venv/bin/python on Linux/macOS
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m uvicorn --factory app.main:app_factory --port 8000
```

Without `DATABASE_URL` the API uses a local SQLite file (fake mode only).

```
cd frontend
npm ci
npm run dev      # http://localhost:5173, proxies /api to :8000
npm test
npm run build
```

## Pilot data audit

Extract the five pack files under `private/` (git-ignored), then from the repo root:

```
python tools/audit.py private
```

It prints aggregate counts only. See `docs/contract-test-plan.md` §7 for the reproduced counts.

## Configuration

Validated by `backend/app/config.py`. Check any environment without starting the server:
`python -m app.config` (exit 1 on invalid configuration; values are never echoed).

| Variable | Default | Live mode |
|---|---|---|
| `APP_MODE` | `fake` | `live` |
| `LOG_LEVEL` | `INFO` | |
| `DATABASE_URL` | SQLite file (compose: PostgreSQL) | Required, must be PostgreSQL |
| `TMS_PROVIDER` | `fake` | Must be `http` |
| `TMS_BASE_URL` | `https://d2fx6o52qv8n2b.cloudfront.net` | Only this task-statement host is allowed, https, no credentials |
| `TMS_TIMEOUT_SECONDS` | `10` | 0–60 |
| `MODEL_PROVIDER` | `fake` | `MODEL_API_KEY` required if not `fake` |
| `MODEL_API_KEY` | empty | |
| `SESSION_SECRET` | empty | Required, ≥ 32 characters |
| `ALLOWED_ORIGINS` | empty (same origin) | Required, explicit `https://` origins, no wildcards |
| `ENABLE_EVAL_ENDPOINTS` | `false` | Enable only on the judging deployment |
| `TMS_KEY_<NAME>` | none | Per-tenant TMS keys, referenced by name from the `tenants` table. Put them in `.env` or a secret store, never in code |
| `TEST_DATABASE_URL` | unset (SQLite) | Set to run the backend tests against PostgreSQL (compose and CI do this) |
| `POLL_INTERVAL_SECONDS` | `300` | Worker poll interval |
| `TMS_FAKE_URL` | unset | Local fake TMS server for `TMS_PROVIDER=fake_http` (fake mode only; 127.0.0.1, localhost or `fake-tms`) |
| `OPERATION_LEASE_SECONDS` | `30` | Worker lease on an operation before restart recovery may take it over |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `recoverai` | Compose database service |

TMS keys are per tenant and never belong in configuration files. `.env` is git-ignored; only
`.env.example` is committed.

## Safety defaults in the baseline

- Every response carries `X-Request-ID` (a safe inbound value is reused, otherwise generated).
- Errors return `{"error": {"code", "message", "request_id"}}`. Unhandled exceptions log only the
  exception type and route; validation errors list field locations, never submitted values.
- Access logs, HTTP client logs and database driver logs are held at WARNING so query strings,
  headers, bodies and SQL parameters (protected customer fields) are not logged, even at DEBUG.
- TMS URLs are built only from the configured base plus a relative `/v1/` path.
- Live mode refuses a fake clock or injected TMS transport.

## Tested runtime versions

Python 3.13.15 (local) / `python:3.13-slim` (container), Node 24.19.0, npm 12.0.2,
PostgreSQL 16 (`postgres:16-alpine`), Docker 29.9.2. Python dependencies are pinned in
`backend/requirements.txt` and `backend/requirements-dev.txt` (compiled with
`uv pip compile --universal` from the `.in` files); frontend in `frontend/package-lock.json`.

## Repository hygiene

`python tools/check_repo_hygiene.py --staged` lists staged files that look like raw pilot data,
local databases, env files, keys or secrets (paths and rule names only). CI runs it on tracked files.

Scorer self-test: `python -m unittest discover -s tests -v`

# RecoverAI

Multilingual NDR (failed-delivery) recovery agent and operations desk for the Dellivery pilot.
Specification: [docs/playbook.md](docs/playbook.md). Discovery note: [docs/discovery.md](docs/discovery.md).
Phase status and evidence: [PROGRESS.md](PROGRESS.md).

Current state: **P0 baseline only.** Scaffold, configuration validation, health routes, fake
clock / TMS / model, migrations baseline and CI. No business logic yet.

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
| db (PostgreSQL 16) | not published | `docker compose exec db psql -U recoverai` |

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
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `recoverai` | Compose database service |

TMS keys are per tenant and never belong in configuration files. `.env` is git-ignored; only
`.env.example` is committed.

## Safety defaults in the baseline

- Every response carries `X-Request-ID` (a safe inbound value is reused, otherwise generated).
- Errors return `{"error": {"code", "message", "request_id"}}`. Unhandled exceptions log only the
  exception type and route; validation errors list field locations, never submitted values.
- Access logs and HTTP client debug logs are disabled so query strings, headers and bodies are not logged.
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

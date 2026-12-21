# Phase tracker

- [x] P0 • Establish the baseline (local gate passed; GitHub CI and repo-timestamp checks pending, see blockers)
- [ ] P1 • Build the TMS client
- [ ] P2 • Survive a lost response
- [ ] P3 • Expose the customer flow
- [ ] P4 • Resolve multilingual cases
- [ ] P5 • Handle silence and safety
- [ ] P6 • Give the desk control
- [ ] P7 • Evaluate and ship

## Evidence log

Phase | Commit | Commands | Passed / failed | Live checks | Blockers | Next step
---|---|---|---|---|---|---
P0 | `bfee2b6` (local, not pushed) | `py tools/audit.py ..\private`; `docker compose up -d --build`; `docker compose exec api alembic upgrade head`; `docker compose exec api pytest -q`; `pytest -q` (local venv); `python -m unittest discover -s tests`; `npm test`; `npm run build`; `APP_MODE=live python -m app.config`; `py tools/check_repo_hygiene.py [--staged]`; clean `git clone` + compose up with no `.env` | Backend 45 passed / 0 failed (local and in container, both in the working tree and a clean clone). Scorer 5 / 0. Frontend 3 / 0, build OK. Live-mode config check exit 1 (expected), fake exit 0. Hygiene: 64 tracked files, 0 findings; injected probe (`.env` + fake key + `.jsonl`) produced 3 findings, exit 1. Health 200 on :8000 and via nginx :8080; readiness 200 with PostgreSQL. | None. No TMS call made in P0 (by design). | GitHub repo not created yet, so the "created after official unlock" timestamp and the GitHub Actions run are unverified. Pilot pack sits at `c:\Ai Application\private` (outside the repo, inside the IDE workspace). | P1 • TMS client. Needs a private sandbox key for its live gate. |

### P0 details

**Changed paths:** `.gitignore`, `.gitattributes`, `.env.example`, `.github/workflows/ci.yml`, `docker-compose.yml`,
`README.md`, `PROGRESS.md`, `backend/**` (app, migrations, tests, Dockerfile, requirements), `frontend/**`
(Vite React TS Tailwind app, Vitest test, Dockerfile, nginx.conf, package-lock.json),
`docs/contract-test-plan.md`, `tools/check_repo_hygiene.py`. `docs/discovery.md` untouched (2 pages, 569 words).

**Pilot input counts** (`audit.py`, aggregates only). All match playbook page 4 and the label table:
NDRs 2,000 / 10 brands. Reasons: CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462,
FUTURE_DELIVERY_REQUESTED 270, CUSTOMER_REFUSED 266, COD_NOT_READY 245. Preferences: hi 675, missing 613,
en 452, ta 260. Cases 300 / 5 brands; en 94, hinglish 88, hi 69, ta 49. Actions: reattempt 97,
address_update 55, prepaid 31, rto 26, no_reply 21, close_politely 20, redirect 18, no_promise 17, opt_out 15.
Distinct sequences 130. PIN correction cases 11.

**Acceptance gate:**

| Gate item | Result | Evidence |
|---|---|---|
| Clean checkout starts with example config in fake mode | PASS | Fresh `git clone` of `bfee2b6`, no `.env`, `docker compose up -d --build`: db healthy, api and web up, migration `0001_baseline` applied, 45 tests passed in container. |
| Health returns 200 | PASS | `GET /api/health` → 200 `{"status":"ok","version":"0.1.0","mode":"fake"}`; `/api/health/ready` → 200 `{"status":"ok","database":"ok"}` (PostgreSQL), both direct and through nginx. |
| Discovery note fits two pages | PASS | Unchanged supplied file, explicit page break, 569 words. |
| CI fails on missing configuration in live mode | PASS locally / CI run pending | `APP_MODE=live python -m app.config` exits 1 listing TMS_PROVIDER, SESSION_SECRET, ALLOWED_ORIGINS (values never echoed). Same check is a CI step; tests `test_live_mode_fails_closed_*`, `test_cli_check_fails_in_live_mode_without_config`. Workflow has not run on GitHub yet. |
| No raw pack file or secret in staged diff | PASS | `check_repo_hygiene.py --staged`: 64 files, 0 findings. `private/` is outside the repo and also git-ignored. |
| Repo creation timestamp after official unlock | NOT VERIFIED | No GitHub repository exists yet. |

**Fixes made during P0:** added `tzdata` (Windows has no IANA tz database for `Asia/Kolkata`); moved a test
model to module scope (FastAPI treated a locally defined body model as a query parameter); added
`pythonpath = ["."]` so `pytest` works inside the container; stopped publishing the DB port because host
port 5432 is blocked on this machine.

**Remaining risks:**
- TMS response field names in the fake (`data`, `next_page`, `serviceable`, write responses) are assumptions
  until confirmed against a private sandbox tenant in P1 (see `docs/contract-test-plan.md` §2).
- The pilot pack lives in the IDE workspace root (`c:\Ai Application\private`), so the IDE can index it.
- `starlette.testclient` prints a deprecation warning (1 warning); harmless for now.
- Python 3.13 is invoked as `py` on this machine; `python` resolves to the Microsoft Store alias.

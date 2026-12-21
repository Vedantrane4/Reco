# Phase tracker

- [x] P0 • Establish the baseline (gate passed; GitHub CI run 1 green; unlock time still to be confirmed by the owner)
- [x] P1 • Build the TMS client (gate passed live; same-AWB-in-two-tenants live part BLOCKED by sandbox, covered by fake test)
- [x] P2 • Survive a lost response (gate passed: real process restart on fake TMS; live sandbox reconcile via client-side simulated loss)
- [ ] P3 • Expose the customer flow
- [ ] P4 • Resolve multilingual cases
- [ ] P5 • Handle silence and safety
- [ ] P6 • Give the desk control
- [ ] P7 • Evaluate and ship

## Evidence log

Phase | Commit | Commands | Passed / failed | Live checks | Blockers | Next step
---|---|---|---|---|---|---
P0 | `bfee2b6`, `11131fb` (pushed to `Vedantrane4/RecoverAI`) | `py tools/audit.py ..\private`; `docker compose up -d --build`; `docker compose exec api alembic upgrade head`; `docker compose exec api pytest -q`; `pytest -q` (local venv); `python -m unittest discover -s tests`; `npm test`; `npm run build`; `APP_MODE=live python -m app.config`; `py tools/check_repo_hygiene.py [--staged]`; clean `git clone` + compose up with no `.env` | Backend 45 passed / 0 failed (local and in container, both in the working tree and a clean clone). Scorer 5 / 0. Frontend 3 / 0, build OK. Live-mode config check exit 1 (expected), fake exit 0. Hygiene: 64 tracked files, 0 findings; injected probe (`.env` + fake key + `.jsonl`) produced 3 findings, exit 1. Health 200 on :8000 and via nginx :8080; readiness 200 with PostgreSQL. GitHub Actions run #1 on `11131fb`: success. | None. No TMS call made in P0 (by design). | Repo is public, created 2026-12-21T12:29:51Z; the owner must confirm this is after the official unlock. | — |
P1 | see git log (P1 commit) | `pytest -q` (SQLite, local); `docker compose exec api pytest -q` (PostgreSQL via `TEST_DATABASE_URL`); `alembic upgrade head` (0002); `python -m app.cli.tms_setup create-tenant` ×2 / `inspect` / `create-ndr` / `lookup-awb`; `python -m app.cli.tenants add` ×2; `TMS_PROVIDER=http python -m app.worker --once` ×3; psql count queries; scorer, frontend, live-mode check, hygiene | Backend 85 passed / 0 failed on SQLite and 85 / 0 on PostgreSQL 16. Scorer 5 / 0. Frontend 3 / 0, build OK. Live-mode config exit 1. | Two private sandbox tenants (A, B). Poll 1: A and B each 40 pages, 2,000 events, 2,000 conversations, 138 s total, no 429. Synthetic NDR created in B; B re-poll: 41 pages, 2,001 records, new events 1, new conversations 1, two HTTP 500s retried. A re-poll: 40 pages, new events 0, new conversations 0, five HTTP 500s retried. Final DB: A 2,000/2,000, B 2,001/2,001 events/conversations, 0 events without exactly one conversation, 0 cross-tenant rows, 0 alerts. Live isolation: B's key sees 0 records for A's AWB (A's key sees 1). No `Bearer`/key in logs. | Sandbox ignores a requested AWB, so "same AWB in two tenants" can only be shown with the fake TMS (test passes). Webhook registration not exercised live: needs a public HTTPS URL (P7 deployment). | P2 • operation ledger and lost-response recovery. |

P2 | see git log (P2 commit) | `pytest -q` (SQLite, local); `docker compose exec api pytest -q` (PostgreSQL); `alembic upgrade head` (0003); `pytest tests/test_restart.py`; `tms_setup probe-write` (sandbox B); `app.cli.ops reattempt` ×2 with `TMS_PROVIDER=http` (sandbox B); scorer; frontend; live-mode check; hygiene | Backend 110 passed / 0 failed on SQLite and 110 / 0 on PostgreSQL 16. Scorer 5 / 0. Frontend 3 / 0, build OK. Live-mode config exit 1; `fake_http` refused in live mode. | Probe on sandbox B: write 200 + `REATTEMPT_SCHEDULED` timeline entry; same key + same body → no new entry; same key + different body → original returned, change not applied; +4 days and Sunday → 422 `BAD_DATE`; bad slot → 422 `BAD_SLOT`. Ledger run 1 (correction): v1 morning superseded, v2 afternoon confirmed, 1 new remote `REATTEMPT_SCHEDULED`, 1 verified reply. Ledger run 2 (response discarded client-side after a real commit): `operation.unknown` → reconciled from the real timeline (1 new matching event, no resend) → SUCCEEDED, 1 verified reply. | Live fault injection into the hosted TMS is avoided by design; the restart gate runs on the fake TMS HTTP server. | P3 • evaluator routes and customer chat on the same service. |

### P2 details

**Changed paths:** `backend/app/{operations,rules,templates}.py`, `backend/app/models.py` (proposals, operations,
timeline_events, messages; conversation owner/opted_out), `backend/migrations/versions/0003_operations.py`,
`backend/app/tms/{fake,fake_server,client,destinations}.py`, `backend/app/{config,services,worker}.py`,
`backend/app/cli/{ops,tms_setup}.py`, `backend/tests/{test_operations,test_restart,test_config,test_infrastructure}.py`,
`docs/tms-contract.md`, `README.md`.

**Gate (playbook P2):**

| Requirement | Evidence | Result |
|---|---|---|
| Real application restart after a fake TMS commit | `test_restart.py`: fake TMS HTTP process; worker #1 subprocess dispatches, TMS commits and withholds the response; worker #1 is hard-killed with the operation `DISPATCHING`; after the 3 s lease, worker #2 (`--ops-once`) logs `recovered 1 operations`, reconciles from the timeline and reports `SUCCEEDED` | PASS |
| Remote side effects = 1 | Same test: fake TMS `REATTEMPT_SCHEDULED` entries = 1, POST writes = 1 (no resend) | PASS |
| Distinct operation keys = 1 | Same test: Idempotency-Keys seen by the TMS = `[op.id]` | PASS |
| Success messages = 1 | Same test: `reattempt.verified` messages = 1, `operation.verified` timeline events = 1 | PASS |
| Disconnect before commit | `test_disconnect_before_commit_is_resent_with_same_key`: `not_sent`, no message, resent after backoff with the same key, effects 1 | PASS |
| Delayed visibility | `test_delayed_visibility_resend_is_deduplicated_by_the_tms`: timeline hidden 60 s, resend with the same key is replayed by the TMS, effects 1 | PASS |
| Competing operator update | `test_competing_update_after_our_commit_goes_to_review` (superseded) and `..._without_our_commit_is_a_conflict`: NEEDS_REVIEW, desk alert, review reply, no success claim, no resend | PASS |

**Other evidence:** a correction creates vN+1 and the old version can't be confirmed (Hinglish fixture:
only afternoon written, reply "23 December ka afternoon slot book ho gaya hai."). A bare yes with no
proposal makes 0 writes (challenge 32). Two concurrent yes turns produce 1 operation and 1 booking
(challenge 02). Two workers can't both dispatch (lease). Consent is re-validated after IST midnight
(challenge 15). +4 days, the past and Sunday are refused before any write (challenges 04, 14). An old
booking matching the proposed slot isn't treated as success (challenge 27). STOP or takeover after
confirmation cancels before the send with 0 writes. STOP after an ambiguous send never resends and goes
to the desk without messaging the customer. Expired leases are recovered both before and after the send.
A TMS 422 fails honestly with a "rejected" reply. The migration matches the models.

**Decisions and assumptions:**
- Same-day slots are allowed (the sandbox accepts today). The cut-off is an open operations question.
- Reply templates exist for English and Hinglish only. Hindi and Tamil fall back to English until P4,
  which needs native review.
- The guards use `conversations.owner` / `opted_out`. P5 adds durable opt-out records and P6 the takeover UI.
- `GuardError` codes (`stale_proposal`, `no_proposal`, `sunday`, …) are what P3/P4 turn into customer replies.

**Remaining risks:**
- Correctness against courier duplicates relies on the TMS honouring Idempotency-Key. This was confirmed
  live for the same key, and a reused key with a different body is silently ignored, so each correction
  always gets a new key.
- The compose dev worker runs in fake mode, but the dev DB holds the two sandbox tenants, so each
  5-minute poll logs `auth_failed` plus an alert. Set `TMS_PROVIDER=http` in `.env` to poll the sandbox,
  or remove those tenants.
- The live runs used AWBs in private tenant B. One of them was already booked by the P2 probe, which the
  ledger correctly treated as prior state.

### P1 details

**Changed paths:** `backend/app/{models,ingest,services,secrets,worker,main,observability}.py`,
`backend/app/tms/{client,ratelimit,schemas,errors,fake}.py`, `backend/app/cli/{tms_setup,tenants}.py`,
`backend/migrations/versions/0002_ingestion.py`, `backend/migrations/env.py`,
`backend/tests/{conftest,test_ratelimit,test_tms_client,test_ingest,test_infrastructure}.py`,
`docker-compose.yml` (worker service, test DB, optional `.env`), `docker/db-init/01-test-database.sql`,
`frontend/nginx.conf`, `.github/workflows/ci.yml` (PostgreSQL test run), `docs/tms-contract.md`,
`docs/contract-test-plan.md`, `README.md`.

**Required tests (playbook P1):**

| Fault | Test | Result |
|---|---|---|
| Page 2 returns 500 once | `test_page_2_returns_500_once_is_retried_without_duplicates`: pages requested 1, 2, 2, 3; 120 events, 120 conversations; re-poll adds 0 | PASS |
| Repeated next_page | `test_repeated_next_page_stops_and_alerts_with_safe_cursor`: stops after 2 list calls; one `pagination_loop` alert with `tenant=<8 chars> status=open page=2 next_page=2`, no key or customer data | PASS |
| 31 simultaneous calls | `test_31_simultaneous_calls_31st_waits_other_key_unaffected`: 30 calls at t0, call 31 at ≥ t0+60 s, key B's call at t0; server limit never tripped | PASS |
| Webhook dropped | `test_webhook_dropped_next_poll_discovers_event_exactly_once`; also live (B re-poll found the new sandbox NDR once) | PASS |

**Other evidence:** background reads pause at 25/30 while interactive keeps 5 slots; two limiter instances
share one budget; retries consume budget; 429 waits ≥ Retry-After (seconds and HTTP-date); 5xx/timeouts
retried with capped jittered backoff, bounded attempts and a 90 s deadline; 400/401/403/404/422 not retried;
writes return `success` / `rejected` / `unknown` (5xx, dropped response after commit) / `not_sent`
(connect error, 429 exhausted) and are never blindly resent; 2,000 records = 40 list calls and 0 shipment
reads; page shift while records close triggers an overlapping pass; simultaneous webhook + poll → 1 event,
1 conversation; forged webhook payload ignored (data re-read from TMS); migration matches ORM
(`compare_metadata` empty). Challenge rows covered: 11 (ingestion and rate-budget part), 25, 26.

**Fixes made during P1:**
- Real leak found by the log canary test: at DEBUG, the `aiosqlite` driver logged SQL parameters
  including protected customer fields. Database driver and SQLAlchemy engine loggers are now pinned to
  WARNING in `configure_logging`.
- The worker exited when the schema was missing. The loop now logs the error type and retries; compose
  restarts it.
- nginx cached the API container IP, giving 502 after the API was recreated. It now re-resolves through
  Docker DNS.
- The rate-limiter lock was bound to one event loop. Locks are now kept per loop.

**Remaining risks:**
- Write response shapes, timeline event names after writes and Idempotency-Key replay semantics are
  assumptions in the fake until P2 confirms them in a private tenant.
- On SQLite the rate budget is shared only within one process. PostgreSQL (advisory lock) is required for
  multiple workers. Compose and CI use PostgreSQL.
- Every new sandbox tenant has 2,000 open NDRs, so a full poll needs about 65 s of budget per tenant.
  Interactive traffic keeps 5 reserved slots meanwhile.
- `ndr_events.protected_*` columns are plain JSON (not encrypted at rest yet). They are never logged.
- `.env` holds two sandbox keys (git-ignored, verified unstaged).

### P0 details

**Pilot input counts** (`audit.py`, aggregates only). All match playbook page 4 and the label table:
NDRs 2,000 / 10 brands. Reasons: CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462,
FUTURE_DELIVERY_REQUESTED 270, CUSTOMER_REFUSED 266, COD_NOT_READY 245. Preferences: hi 675, missing 613,
en 452, ta 260. Cases 300 / 5 brands; en 94, hinglish 88, hi 69, ta 49. Actions: reattempt 97,
address_update 55, prepaid 31, rto 26, no_reply 21, close_politely 20, redirect 18, no_promise 17, opt_out 15.
Distinct sequences 130. PIN correction cases 11.

| Gate item | Result | Evidence |
|---|---|---|
| Clean checkout starts with example config in fake mode | PASS | Fresh `git clone` of `bfee2b6`, no `.env`: db healthy, api and web up, migration applied, 45 tests passed in container. |
| Health returns 200 | PASS | `/api/health` and `/api/health/ready` → 200, direct and through nginx. |
| Discovery note fits two pages | PASS | Unchanged supplied file, explicit page break, 569 words. |
| CI fails on missing configuration in live mode | PASS | Local exit 1; CI step present; GitHub Actions run #1 succeeded. |
| No raw pack file or secret in staged diff | PASS | `check_repo_hygiene.py --staged`: 0 findings. |
| Repo creation timestamp after official unlock | OWNER TO CONFIRM | Public repo created 2026-12-21T12:29:51Z. |

P0 fixes: `tzdata` for Windows, module-scope test model, `pytest` pythonpath, DB port unpublished (host 5432 blocked).

# Submission

## A. What I built

Equipment Rental Desk is a full-stack community tool library management system built with FastAPI, PostgreSQL, SQLAlchemy, Alembic, and Vue 3 TypeScript. Core rental rules include item state transitions, 48-hour reservation expiry, 7-day rentals with IST calendar-day late fees capped at ₹200 and replacement value, the 3-active-loan limit, a ₹100 outstanding-balance and 14-day overdue block, return fee settlement, and reversible member suspension. Staff can add funds to member wallets and use wallet balances to settle outstanding fees; wallet top-ups and fee payments are recorded as distinct transaction types. The Vue frontend covers inventory, member statements, overdue tracking, and wallet/payment workflows. Automated tests verify domain boundaries, database constraints, multi-threaded PostgreSQL concurrency, API contracts, idempotent seeding, and frontend views. Docker Compose, Render, Vercel, Neon migration/seed scripts, and GitHub Actions CI are committed (`af10f79`, `d317008`); M6 is committed as `d8eb8e5`. The public Vercel UI serves asset hashes matching the current local production build; the deployment SHA and project settings remain unverified without dashboard access.

**Implementation and AI assistance:** I implemented M0–M3 manually over approximately eight hours, using ChatGPT for assistance and terminal commands for setup, implementation, and verification. The prompt log summarizes that assistance.

## B. Three design decisions

### Decision 1

- **Decision:** Store outstanding `Member.fee_balance_paise` and spendable `Member.wallet_balance_paise` as integer paise balances; update them transactionally on returns, top-ups, and wallet-funded payments. Record each wallet transaction with its type and amount.
- **Alternative:** Recompute balances dynamically via `SUM(fee_charged_paise) - SUM(amount_paise)`.
- **Why:** Updating a locked `Member` row with `SELECT ... FOR UPDATE` prevents concurrent wallet overdraw and fee over-settlement, allows non-zero opening fee balances without fabricating loan rows, and guarantees both balances remain nonnegative at the database level.
- **Cost:** Requires strict transactional discipline because balance mutations bypassing services would diverge from loan/payment sums.

### Decision 2

- **Decision:** Enforce reservation expiry lazily during read and write operations (`get_item`, `list_items`, `reserve`, `checkout`, `cancel_reservation`) rather than relying on a background cron job.
- **Alternative:** Run a periodic scheduler to expire rows every minute.
- **Why:** Lazy expiry guarantees strong consistency at the exact 48-hour boundary without scheduler drift, works seamlessly on free-tier hosting that sleeps when idle, and supports deterministic `X-Test-Clock` testing.
- **Cost:** `GET /items` and `GET /items/{id}` perform short write transactions when expired reservations are found.

### Decision 3

- **Decision:** Lock entities in a strict global order (`Item` → `Member` → `Loan`) using `SELECT ... FOR UPDATE` and enforce single active loan per item with a PostgreSQL partial unique index (`uq_loans_active_item`).
- **Alternative:** Rely on optimistic retries or Python-level locks.
- **Why:** In-process locks fail across workers, whereas deterministic row-lock ordering eliminates deadlocks between concurrent checkout, cancellation, expiry, and maintenance requests while keeping transactions serialized cleanly at PostgreSQL's boundary.
- **Cost:** Bulk expiry must collect candidate IDs first and lock one item at a time to avoid deadlock cycles.

## C. The hardest part

The hardest part was eliminating race conditions and stale reads across concurrent state transitions and `X-Test-Clock` timing (`731507e`, `999f003`, `694fd1c`). Initially, transactions captured timestamps before acquiring `SELECT ... FOR UPDATE` locks, meaning a checkout or payment waiting on a lock could evaluate rules against a pre-lock instant, and bulk expiry risked deadlocking with maintenance transitions. Moving clock reads inside the locked transaction (`current_time(self._clock)` after `lock_member`/`lock_item`) and enforcing `Item` → `Member` → `Loan` lock ordering fixed both bugs, verified by `backend/tests/integration/test_concurrency.py`. Later, `test_seed_is_idempotent_and_reconciles_data` failed because `db_session` ran against the local development database containing staff-modified maintenance states and demo opening balances; isolating seed tests inside the rolled-back transaction and explicitly modeling `OPENING_BALANCES_PAISE` resolved it without overwriting user data.

## D. How I handle failure

Every layer fails explicitly and preserves transactional consistency:
- **Bad request (`422`):** Pydantic and FastAPI validation return the structured `request_validation_error` envelope before reaching services.
- **Rule violation (`403` / `409`):** Typed domain exceptions roll back the session, log a warning with request/entity IDs, and map to stable HTTP errors in `backend/app/api/errors.py`.
- **Database error (`409` / rollback):** Active-item uniqueness conflicts map to `ConcurrentOperation`; other database failures roll back the session.
- **Unexpected exception (`500`):** The handler logs error type, method, path, and request ID, then returns a sanitized response without stack traces or secrets.
- **Frontend deployment:** The UI at `https://equipment-rental-desk-alpha.vercel.app` serves the M6 CSS and JavaScript asset hashes matching the current local production build. The Render API health and items endpoints returned HTTP 200, and its CORS preflight allows the Vercel origin. The exact Vercel deployment SHA and dashboard settings remain unverified.

## E. Milestone log

| Milestone | Status / Date completed | Commit hash |
|---|---|---|
| M0 — Scaffold | Committed (2026-12-08) | `52149cf` |
| M1 — Domain model | Committed (2026-12-08) | `731507e` |
| M2 — Business rules | Committed (2026-12-08) | `999f003` |
| M3 — API | Committed (2026-12-08) | `694fd1c` |
| M4 — UI | Committed (2026-12-08) | `c2e0621` |
| M5 — Deployment | Committed (2026-12-09) | `af10f79`, `d317008` |
| M6 — Documentation | Committed (2026-12-09) | `d8eb8e5` |

## F. If I had two more days

1. **Add authentication and role-based access control** so member vs. volunteer-desk actions use verified identities rather than client-supplied `member_id`.
2. **Paginate member statements and add a backend dashboard summary endpoint** so large histories and inventories scale beyond the current 100-record dashboard slice.
3. **Add Playwright end-to-end tests** running the real Vue frontend against Dockerized FastAPI + PostgreSQL in CI.
4. **Move migrations out of container startup** into a dedicated pre-deploy release job so multi-instance scaling cannot race on `alembic upgrade head`.
5. **Add an immutable audit-event table** recording who placed/cleared maintenance, suspended members, and adjusted balances.

## G. Self-assessment

| Criterion | Score (1–5) | Justification |
|---|---|---|
| Business logic correctness | 5 | All 7 rules, integer-paise math, IST calendar rounding, and concurrency edge cases are enforced in `domain/` and `services/`. |
| Code clarity and structure | 5 | Clean separation across `api/`, `services/`, `domain/`, and `models/`, passing `ruff check` and `ruff format --check`. |
| Error and exception handling | 5 | Distinct domain exceptions map consistently to `403`/`404`/`409`/`422`/`500` JSON envelopes with transactional rollback. |
| Logging and observability | 4 | Structured JSON logs include `timestamp`, `level`, `request_id`, and entity IDs with `WARNING` rejections; no external APM sink yet. |
| Data modelling and persistence | 5 | Strict PostgreSQL check constraints, `uq_loans_active_item` partial index, UTC timestamps, and Alembic migrations. |
| API design | 4 | Resource-oriented `/api/v1` endpoints, OpenAPI docs, and pagination; lacks statement pagination and aggregate dashboard summary. |
| UI usability | 4 | Core flows, state-aware actions, eligibility explanations, and responsive CSS verified with 48 Vitest tests; no browser E2E suite yet. |
| Testing | 5 | 123 backend tests (95% branch-aware coverage, 89%–100% on rules/services) plus 49 frontend unit/component tests. |
| Deployment and operability | 3 | Dockerfiles, Compose, provider configs, seed script, and CI are committed; Render API and Neon DB are live and seeded. The Vercel UI serves assets matching the current local production build; its exact deployment SHA/settings still need dashboard verification. |
| Git hygiene | 4 | M0–M6 milestone commits are present (`52149cf`..`d8eb8e5`) with `.env` excluded; the deployment-investigation documentation update is uncommitted and the final `v1.0` tag remains to be created. |
| Documentation and write-up | 4 | Follows Section 6/7 structure, reports verified coverage and current deployment checks, and includes a reconstructed AI log; final review and tag remain. |

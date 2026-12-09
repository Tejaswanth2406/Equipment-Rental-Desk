# Equipment Rental Desk

## 1. Title and one-liner

**Equipment Rental Desk** (`Problem 1: Equipment Rental Desk`) — A full-stack equipment rental management system for a community tool library that enforces reservation expiry, rental limits, late fees, maintenance locks, and payment rules in a transactional backend API.

---

## 2. Live links

- **Current Vercel production domain:** https://equipment-rentaldesk.vercel.app (currently returns HTTP 500; see deployment status below)
- **Previous UI URL:** https://equipment-rental-desk-alpha.vercel.app
- **API docs URL (Swagger UI):** https://equipment-rental-api-tkt1.onrender.com/docs
- **Health check URL:** https://equipment-rental-api-tkt1.onrender.com/health
- **Authentication:** Not implemented (demonstration API with fictional seeded data; no login credentials required).
- **Cold-start delay:** Render Free and Neon Free may pause during inactivity, and the first request after an idle period can take longer while they resume.

---

## 3. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Backend | Python 3.12, FastAPI, Pydantic | Recommended stack; exposes OpenAPI/Swagger at `/docs` |
| Frontend | Vue 3, TypeScript, Vite, Vue Router | Recommended stack |
| Database | PostgreSQL 18, SQLAlchemy 2, Alembic | Recommended stack; migrations versioned in `backend/migrations/` |
| Backend testing & lint | pytest, pytest-cov, HTTPX, Ruff | Branch-aware coverage and linting |
| Frontend testing | Vitest, Vue Test Utils, jsdom | Component and utility tests |
| Containerization | Docker, Docker Compose, Nginx | Multi-service local stack and Render container image |
| Hosting | Vercel (UI), Render Free (API), Neon (PostgreSQL) | All three are from the recommended free-tier options |

---

## 4. Architecture

### Component & request flow

```text
+-------------------+       HTTPS / JSON        +------------------------+
|   Browser (Vue)   | ------------------------> |   FastAPI (Render)     |
|  Vercel / Nginx   |    VITE_API_BASE_URL     |  main.py + routers     |
+-------------------+ <------------------------ +------------------------+
                              X-Request-ID                   |
                              Error envelope                 v
                                                +------------------------+
                                                |    Service Layer       |
                                                |  services/*.py         |
                                                |  SELECT ... FOR UPDATE |
                                                +------------------------+
                                                             |
                                                             v
                                                +------------------------+
                                                |  Pure Domain Policies  |
                                                |  domain/policies.py    |
                                                +------------------------+
                                                             |
                                                             v
                                                +------------------------+
                                                |  PostgreSQL (Neon/DB)  |
                                                |  SQLAlchemy + Alembic  |
                                                +------------------------+
```

### Top-level folder structure

- `backend/` — Contains the FastAPI application (`app/`), Alembic migrations (`migrations/`), and the pytest suite (`tests/`).
- `frontend/` — Contains the Vue 3 TypeScript web application, Nginx container config, Vercel rewrite config, and Vitest tests.
- `docs/` — Holds architecture notes, API contract examples, frontend handover notes, and business-rule test case specifications.
- `scripts/` — Contains operational helper scripts, including the idempotent `migrate_and_seed.py` runner.
- `.github/` — Contains the GitHub Actions CI workflow (`.github/workflows/ci.yml`) that runs backend and frontend checks on push and pull requests.

### Database design

The PostgreSQL schema is managed by Alembic (`backend/migrations/`) and consists of four tables:

| Table | Responsibility | Key constraints & indexes |
|---|---|---|
| `members` | Member contact info, status (`ACTIVE` / `SUSPENDED`), outstanding `fee_balance_paise`, and spendable `wallet_balance_paise` | Both balances are nonnegative; `ix_members_phone` |
| `items` | Equipment details, `replacement_value_paise`, `condition_note`, lifecycle `status` | `replacement_value_paise > 0`, `ix_items_category`, `ix_items_status` |
| `loans` | Reservations, checkouts, due dates, returns, and `fee_charged_paise` | `fee_charged_paise >= 0`, timestamp order & status consistency checks, partial unique index `uq_loans_active_item` on `item_id` where `status IN ('RESERVED', 'CHECKED_OUT')` |
| `payments` | Wallet transactions (`WALLET_TOP_UP` or `FEE_PAYMENT`, `amount_paise`, `paid_at`, `note`) | Positive amounts and a constrained transaction type; `ix_payments_member_id` |

Relationships: a member can have many loans and many payments (`ondelete="RESTRICT"`), an item can have many historical loans (`ondelete="RESTRICT"`), and at most one active (`RESERVED` or `CHECKED_OUT`) loan per item is enforced at the database level.

### Where the business rules live and why

Pure, time- and money-sensitive calculations (reservation 48-hour expiry, IST calendar-day late fee rounding and caps, 14-day overdue blocking, ₹100 outstanding-balance threshold, 3-active-loan limit, and allowed item state transitions) live in `backend/app/domain/policies.py` with typed exceptions in `backend/app/domain/errors.py`. Transactional wallet top-ups and fee payments are performed under a member row lock in `backend/app/services/payments.py`; payments require both sufficient wallet funds and an outstanding fee balance. Keeping rules in `domain/` and `services/` instead of FastAPI routers or Vue components makes them testable without HTTP and prevents UI-only bypasses.

---

## 5. Running locally

### Prerequisites

- Python 3.12 (`>=3.12,<3.13`)
- `uv`
- Node.js 22+ and `npm`
- Docker Desktop (for local PostgreSQL or full-stack Compose)
- Git

### Environment variables

Copy `.env.example` to `.env` in the repository root and set a local password:

| Variable | Purpose | Local example |
|---|---|---|
| `APP_NAME` | FastAPI application title | `Equipment Rental Desk API` |
| `ENVIRONMENT` | Enables `X-Test-Clock` in `development`/`test` | `development` |
| `LOG_LEVEL` | Application log level | `INFO` |
| `DATABASE_URL` | PostgreSQL connection URL (normalized to `postgresql+psycopg://`) | `postgresql+psycopg://rental_user:<pw>@localhost:5432/equipment_rental` |
| `CORS_ORIGINS` | JSON array of allowed browser origins (no `*` or paths) | `["http://localhost:5173","http://127.0.0.1:5173"]` |
| `POSTGRES_PASSWORD` | Password used by the local Postgres container in `compose.yml` | `<pw>` |

Frontend (`frontend/.env`, optional for local dev): `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1` (falls back to `http://127.0.0.1:8000/api/v1` when omitted).

### Option A: One-command Docker Compose stack (DB + API + UI)

```powershell
Copy-Item .env.example .env
# Edit .env so POSTGRES_PASSWORD and DATABASE_URL share your chosen local password,
# and include http://localhost:8080 in CORS_ORIGINS if testing the Compose frontend.
docker compose up -d --build
uv run python scripts/migrate_and_seed.py
```

Compose exposes the UI at `http://localhost:8080`, API at `http://127.0.0.1:8000`, Swagger UI at `http://127.0.0.1:8000/docs`, and health check at `http://127.0.0.1:8000/health`.

### Option B: Native dev servers (clean machine)

```powershell
Copy-Item .env.example .env
# Edit .env with your local password
docker compose up -d db
uv sync
uv run python scripts/migrate_and_seed.py
uv run uvicorn app.main:app --app-dir backend --reload
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

---

## 5a. Deployment

The repository includes deployment artifacts for **Neon** (PostgreSQL), **Render** (`render.yaml`, `backend/Dockerfile`), and **Vercel** (`vercel.json`, `frontend/vercel.json`), plus CI (`.github/workflows/ci.yml`) and `scripts/migrate_and_seed.py`. M5 deployment configuration is committed (`af10f79`, `d317008`), and the Render backend and Neon PostgreSQL database are live, migrated, and seeded. M6 frontend and documentation changes are committed on `main` as `d8eb8e5`.

**Vercel deployment status (checked 2026-12-09):** The current production domain `https://equipment-rentaldesk.vercel.app` returns HTTP 500 with `FUNCTION_INVOCATION_FAILED`. The supplied deployment URL is protected and redirects to Vercel login, so its build/runtime logs and project settings could not be inspected. The previous `https://equipment-rental-desk-alpha.vercel.app` URL still returns HTTP 200 and serves an older static build. The repository root contains a Python `pyproject.toml`; a root-level `vercel.json` explicitly builds `frontend/` as static output so Vercel does not auto-detect a Python function when the project root is `.`. Treat the issue as resolved only after Vercel deploys the new commit and the production domain returns HTTP 200. A Render API CORS preflight returned HTTP 400 for the current domain and HTTP 200 for the previous domain; update Render's `CORS_ORIGINS` before using the new domain.

### Step-by-step hosted deployment

1. **Database (Neon — manual dashboard step):**
   - Create a Neon PostgreSQL project in Singapore (`ap-southeast-1`) and copy the connection string (`postgresql://...`). `Settings.normalize_database_url` in `backend/app/core/config.py` automatically normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://`.
2. **Backend (Render — `render.yaml` + `backend/Dockerfile`):**
   - Connect the GitHub repository to Render (`equipment-rental-api`). `render.yaml` specifies `runtime: docker`, `plan: free`, `region: singapore`, `dockerfilePath: ./backend/Dockerfile`, `dockerContext: .`, and `healthCheckPath: /health`.
   - Manual environment variables in the Render dashboard (`sync: false` in `render.yaml`):
     - `DATABASE_URL`: your Neon PostgreSQL connection string (stored as a secret in Render, never in Git).
     - `CORS_ORIGINS`: `["https://equipment-rentaldesk.vercel.app","https://equipment-rental-desk-alpha.vercel.app"]` (keep both while the previous UI URL remains in use).
   - On startup, `backend/Dockerfile` runs `alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` so pending migrations apply before serving traffic.
3. **Seed hosted database (one-time or re-seed):**
   - Run the migrate-and-seed script locally pointing `DATABASE_URL` at Neon (or from Render Shell):
     ```powershell
     $env:DATABASE_URL = "<your-neon-connection-string>"
     uv run python scripts/migrate_and_seed.py
     Remove-Item Env:DATABASE_URL
     ```
   - `seed_database()` is idempotent (`insert-if-missing` by deterministic UUIDs) and preserves existing modified records.
4. **Frontend (Vercel — repository root + `vercel.json`):**
   - Set Vercel **Root Directory** to the repository root (`.`). The root `vercel.json` explicitly selects Vite, installs the frontend lockfile with `npm ci --prefix frontend`, builds it with `npm --prefix frontend run build`, and publishes `frontend/dist` as static output; it also rewrites routes to `/index.html` for Vue Router history mode.
   - This monorepo root contains a Python `pyproject.toml`; the root Vercel config is essential to prevent Python auto-detection. Do not configure this project as a Python/serverless function: the frontend is a static Vite build and has no Vercel runtime functions. If using `frontend` as Root Directory instead, Vercel uses `frontend/vercel.json`.
   - Manual environment variable in Vercel Project Settings: `VITE_API_BASE_URL=https://equipment-rental-api-tkt1.onrender.com/api/v1` (note: `.env.*` files such as `frontend/.env.production` are gitignored, so Vercel must define this variable in its dashboard so Vite embeds the Render URL at build time).
   - Ensure Render's `CORS_ORIGINS` includes `https://equipment-rentaldesk.vercel.app` (and the previous alpha origin only if it is still used).
   - Before redeploying, verify in Vercel that the connected repository is `Tejaswanth2406/Equipment-Rental-Desk`, the production branch is `main`, and Root Directory is `.`. These are dashboard settings and cannot be confirmed from this repository.

### Redeploying & re-seeding after code changes

- Pushing to `main` triggers `.github/workflows/ci.yml`; provider auto-deploys depend on their Git integration and project settings. Do not treat a successful push or GitHub CI run alone as proof that a provider deployed the commit.
- After a Vercel deployment, verify the deployment's source commit and status in the Vercel dashboard. Then confirm the public HTML references the expected built assets, those assets return HTTP 200, and the UI can reach the API.
- To re-seed missing demo rows without overwriting existing data, run `uv run python scripts/migrate_and_seed.py` with `DATABASE_URL` set to the target database.

---

## 6. Running tests and coverage

Tests require local PostgreSQL (`ENVIRONMENT=development` and local `equipment_rental` database for rollback-isolated tests, plus `equipment_rental_m2_test` for multi-thread concurrency tests).

### One-time concurrency database setup

```powershell
$env:PYTHONPATH = 'backend'
uv run python backend\tests\prepare_concurrency_database.py
```

### Commands

```powershell
# Run all backend tests (123 tests)
uv run pytest backend/tests -q

# Run backend tests with branch-aware coverage (saved in coverage.txt)
uv run pytest --cov=app --cov-branch --cov-report=term-missing

# Lint and formatting
uv run ruff check backend scripts
uv run ruff format --check backend scripts

# Frontend tests and production build (run inside frontend/)
cd frontend
npm test
npm run build
```

### Coverage summary (from `coverage.txt`)

- **Backend overall:** **95%** (1,126 statements, 39 missed; 208 branches, 25 partial; **123 passed**).
- **Business-rules layer (`domain/` + `services/`):**
  - `backend/app/domain/policies.py`: **99%**
  - `backend/app/domain/errors.py`: **100%**
  - `backend/app/domain/clock.py`: **100%**
  - `backend/app/services/payments.py`: **95%**
  - `backend/app/services/members.py`: **98%**
  - `backend/app/services/maintenance.py`: **94%**
  - `backend/app/services/rentals.py`: **89%**
  - `backend/app/services/_shared.py`: **78%**
- **Frontend:** **49 passed** across 6 Vitest test files (`npm test`).

### What is covered vs. deliberately uncovered

- **Covered:** All 7 business rules and boundary values (47h59m vs 48h00m/48h01m, 7-day due date, IST calendar-day late fee, ₹200 and replacement-value caps, ₹100.00 vs ₹100.01 balance, 14-day overdue threshold, 3-active-loan limit, wallet top-ups and wallet-funded fee payments), DB check constraints and partial unique index, multi-threaded PostgreSQL locking/deadlock avoidance, idempotent seeding, API validation/error envelopes, `X-Request-ID` correlation, and frontend component flows.
- **Deliberately not covered:** Defensive corrupt-state guards in `services/rentals.py` / `services/maintenance.py` (reachable only if DB invariants were violated externally), fallback `IntegrityError` re-raise paths in `services/_shared.py`, the `if __name__ == "__main__":` CLI guard in `seed.py`, and live browser-to-Docker E2E automation (tested manually against Docker Compose).

---

## 7. API overview

All business endpoints are prefixed with `/api/v1`. Interactive Swagger UI is served at `/docs` and OpenAPI JSON at `/openapi.json`.

| Method | Path | Purpose | Main error codes |
|---|---|---|---|
| `GET` | `/health` | Process liveness check | `403` (if `X-Test-Clock` used in production) |
| `POST` | `/api/v1/members` | Register a member | `422` (`request_validation_error`) |
| `GET` | `/api/v1/members` | List members (`limit`, `offset`) | `422` |
| `GET` | `/api/v1/members/{member_id}` | Get member details | `404` (`member_not_found`), `422` |
| `PATCH` | `/api/v1/members/{member_id}` | Update member name/phone | `404`, `422` |
| `POST` | `/api/v1/members/{member_id}/suspend` | Suspend a member | `404` |
| `POST` | `/api/v1/members/{member_id}/reactivate` | Reactivate a member | `404` |
| `GET` | `/api/v1/members/{member_id}/statement` | Loans, fees, payments, balance, eligibility reasons | `404` |
| `POST` | `/api/v1/members/{member_id}/wallet/top-ups` | Staff adds funds to a member wallet | `404`, `422` (`invalid_monetary_amount`) |
| `POST` | `/api/v1/items` | Create equipment item | `422` |
| `GET` | `/api/v1/items` | List/filter items (`search`, `category`, `available_only`, `limit`, `offset`) | `422` |
| `GET` | `/api/v1/items/{item_id}` | Get item (enforces reservation expiry) | `404` (`item_not_found`), `422` |
| `PATCH` | `/api/v1/items/{item_id}` | Update item profile fields | `404`, `422` |
| `POST` | `/api/v1/items/{item_id}/reserve` | Reserve available item for a member | `404`, `409` (`item_unavailable`, `member_ineligible`, `member_suspended`, `concurrent_operation`) |
| `POST` | `/api/v1/items/{item_id}/checkout` | Check out active reservation (`7` days) | `403` (`reservation_not_owned`), `404`, `409` (`reservation_expired`, `item_unavailable`, `member_ineligible`, `member_suspended`) |
| `POST` | `/api/v1/items/{item_id}/maintenance` | Place item under maintenance (cancels reservation if reserved) | `404`, `409` (`invalid_state_transition`) |
| `DELETE` | `/api/v1/items/{item_id}/maintenance` | Release maintenance to available | `404`, `409` (`invalid_state_transition`) |
| `POST` | `/api/v1/loans/{loan_id}/return` | Return checked-out loan and apply late fee | `404` (`loan_not_found`), `409` (`loan_not_returnable`, `invalid_state_transition`) |
| `POST` | `/api/v1/loans/{loan_id}/cancel` | Cancel member's reservation | `403` (`reservation_not_owned`), `404`, `409` (`reservation_expired`, `invalid_state_transition`) |
| `GET` | `/api/v1/loans/overdue` | List checked-out loans past `due_at` | `422` |
| `POST` | `/api/v1/members/{member_id}/payments` | Pay outstanding fees from the member wallet | `404`, `409` (`payment_exceeds_balance`, `wallet_insufficient_funds`), `422` (`invalid_monetary_amount`) |

---

## 8. Business rules and assumptions

### Rule mapping

| Rule | Enforced in | Verified by |
|---|---|---|
| **1. Item state machine** (`AVAILABLE → RESERVED → CHECKED_OUT → AVAILABLE`, derived `Overdue`, `UNDER_MAINTENANCE` overrides) | `domain/policies.py` (`require_item_transition`, `is_overdue`), `services/rentals.py`, `services/maintenance.py`, `models/loan.py` (`uq_loans_active_item`) | `test_domain_policies.py`, `test_rentals.py`, `test_maintenance.py`, `test_constraints.py`, `test_concurrency.py` |
| **2. 48h reservation expiry on reads & writes** | `domain/policies.py` (`reservation_is_expired`), `services/rentals.py` (`expire_item_reservation`, `expire_reservations`, `get_item`, `list_items`, `reserve`, `checkout`, `cancel_reservation`) | `test_domain_policies.py::test_reservation_expiry_boundary`, `test_rentals.py`, `test_api.py` |
| **3. 7-day rental period, ₹10/day IST calendar-day late fee, capped at ₹200 and replacement value** | `domain/policies.py` (`late_fee_paise`), `services/rentals.py` (`checkout`, `return_loan`) | `test_domain_policies.py::test_late_fee_uses_calendar_days_and_caps`, `test_rentals.py` |
| **4. Max 3 active loans** (`RESERVED`, `CHECKED_OUT`, `Overdue`) | `domain/policies.py` (`active_loan_count`, `member_eligibility_reasons`), `services/_shared.py` (`require_member_eligibility`) | `test_domain_policies.py::test_member_balance_boundary_and_active_loan_limit`, `test_rentals.py` |
| **5. Block if balance > ₹100 (10,000 paise) or any loan > 14 days overdue** | `domain/policies.py` (`is_overdue_more_than_block_period`, `member_eligibility_reasons`), `services/_shared.py` | `test_domain_policies.py`, `test_rentals.py::test_balance_over_100_rupees_and_long_overdue_block_reservation` |
| **6. Return adds fee to balance; wallet-funded fee payments debit both balances** | `services/rentals.py` (`return_loan`), `services/payments.py` | `test_rentals.py::test_return_updates_fee_balance_and_double_return_is_rejected`, `test_account_operations.py`, `test_api.py` |
| **7. Suspended members cannot transact; reversible & keeps history** | `services/_shared.py` (`require_member_eligibility`), `services/members.py` (`suspend`, `reactivate`, `get_statement`) | `test_account_operations.py`, `test_api.py::test_suspended_member_cannot_reserve_through_api` |

### Numbered assumptions

1. **Exact 48-hour expiry:** A reservation expires at `now >= reserved_at + 48h` (47h59m is valid; 48h00m is expired).
2. **IST calendar-day late fees:** Any return strictly after `due_at` (`returned_utc > due_utc`) charges at least 1 day (`max(1, (returned_ist_date - due_ist_date).days) * 1000` paise), capped at `min(20_000, item.replacement_value_paise)`.
3. **14-day overdue boundary:** Loans overdue by `<= 14` days still permit renting; `now > due_at + 14 days` blocks new reservations and checkouts.
4. **Derived overdue status:** Overdue is computed dynamically from `Loan.status == CHECKED_OUT` and `due_at < now`, never stored as a separate item status.
5. **Maintenance while checked out:** Staff may place a `CHECKED_OUT` item into `UNDER_MAINTENANCE`; the open loan continues, and returning it keeps the item `UNDER_MAINTENANCE` until staff explicitly clears maintenance.
6. **Stored balances and wallet ledger:** `Member.fee_balance_paise` stores outstanding fees; `wallet_balance_paise` stores spendable funds. Staff top-ups and wallet-funded fee payments update balances and append typed transaction records atomically.
7. **Deterministic lock ordering:** Cross-entity operations lock `Item` → `Member` → `Loan` consistently (`SELECT ... FOR UPDATE`) to prevent deadlocks.

---

## 9. Error handling and logging

- **Unified JSON error envelope (`backend/app/api/errors.py`):** Every error returns `{"error": {"code": "<stable_code>", "message": "<human_message>", "details": ...}}`.
  - **Validation errors (`422`):** Pydantic `RequestValidationError` (`request_validation_error`) and domain input errors (`invalid_monetary_amount`, `invalid_time`).
  - **Missing resources (`404`):** `member_not_found`, `item_not_found`, `loan_not_found`.
  - **Ownership / environment restriction (`403`):** `reservation_not_owned` or `X-Test-Clock` used in `production`.
  - **Business conflicts (`409`):** `item_unavailable`, `member_ineligible`, `member_suspended`, `reservation_expired`, `invalid_state_transition`, `loan_not_returnable`, `payment_exceeds_balance`, `wallet_insufficient_funds`, `concurrent_operation`.
  - **Unexpected errors (`500`):** Logged server-side (`Unhandled API error` with `error_type`, `method`, `path`, `request_id`) and returned as a sanitized `internal_server_error` response without stack traces or internal secrets.
- **Structured logging & correlation ID (`backend/app/core/logging.py`, `backend/app/main.py`):**
  - Logs emit single-line JSON with `timestamp` (UTC), `level`, `logger`, `message`, `request_id` (read from incoming `X-Request-ID` or generated as UUIDv4 and echoed in the `X-Request-ID` response header), and contextual IDs (`member_id`, `item_id`, `loan_id`, `payment_id`, `duration_ms`).
  - Business-rule rejections log at `WARNING` with rejection reason and entity IDs; normal lifecycle completions log at `INFO`. Request/response bodies and credentials are never logged.
  - On Render, structured logs are viewable in **Dashboard → Service → Logs**.

---

## 10. Reviewer aids

- **Time-travel clock (`X-Test-Clock`):** Send an ISO 8601 timezone-aware header (e.g. `X-Test-Clock: 2025-01-10T10:00:00Z`) in `development` or `test` environments to test 48h expiry, 7-day due dates, IST late fees, and 14-day blocking. Rejected with `403` when `ENVIRONMENT=production`.
- **Re-seed command:** `uv run python scripts/migrate_and_seed.py` (idempotent; loads 8 fictional members, 12 items, 8 loans, and 3 payments).
### Milestone history

| Milestone | Scope | Status | Commit hash |
|---|---|---|---|
| M0 — Scaffold | Repository structure, tooling, `.env.example`, README skeleton | Committed (2026-12-08) | `52149cf` |
| M1 — Domain model | Models, Alembic migrations, seed script, business-rule test cases | Committed (2026-12-08) | `731507e` |
| M2 — Business rules | Service layer, locking, clock abstraction, unit/service/concurrency tests | Committed (2026-12-08) | `999f003` |
| M3 — API | FastAPI routers, schemas, error envelopes, `X-Test-Clock`, API tests | Committed (2026-12-08) | `694fd1c` |
| M4 — UI | Vue 3 TypeScript web application and Vitest suite | Committed (2026-12-08) | `c2e0621` |
| M5 — Deployment | Dockerfiles, Compose, `render.yaml`, `vercel.json`, `migrate_and_seed.py`, CI; Render & Neon live | Committed (2026-12-09) | `af10f79`, `d317008` |
| M6 — Documentation | Frontend polish/redesign, `README.md`, `SUBMISSION.md`, `PROMPTS.md`, and final verification | Committed (2026-12-09) | `d8eb8e5` |

### Documentation & verification files
  - [docs/m1-m2-business-rule-test-cases.md](./docs/m1-m2-business-rule-test-cases.md)
  - [docs/m2-architecture.md](./docs/m2-architecture.md)
  - [docs/m3-api-architecture.md](./docs/m3-api-architecture.md)
  - [docs/m4-frontend-integration.md](./docs/m4-frontend-integration.md)
  - [coverage.txt](./coverage.txt)
  - OpenAPI & Swagger UI: `/openapi.json` and `/docs` when running.

---

## 11. Known limitations

- **No authentication or authorization:** Member IDs are supplied by API clients and are not verified user identities; the deployment is strictly for demonstration.
- **No Stretch features implemented:** Waitlists, email/SMS notification outbox, and PDF statement export are not implemented.
- **Unpaginated statements & dashboard cap:** `GET /api/v1/members/{member_id}/statement` returns full loan/payment history without pagination, and the dashboard summarizes only the first 100 items and 100 members returned by `/api/v1/items` and `/api/v1/members`.
- **Unbounded free-text fields & no global body size limit:** `condition_note` and `Payment.note` do not enforce an explicit character cap in Pydantic schemas, and no global rate limiter is configured.
- **Single-instance startup migrations:** `backend/Dockerfile` runs `alembic upgrade head` on container start, which assumes a single Render Free instance rather than multi-replica horizontal scaling.

---

## 12. AI and third-party usage

During M0–M3,implemented the project manually over approximately eight hours, using ChatGPT for assistance and running commands in the terminal. AI assistance was also used for later implementation review, test refinement, deployment configuration, and documentation. Suggested code and configuration were reviewed; verification commands and results are listed in [PROMPTS.md](./PROMPTS.md). Third-party libraries are pinned in `pyproject.toml`, `uv.lock`, and `frontend/package.json`.

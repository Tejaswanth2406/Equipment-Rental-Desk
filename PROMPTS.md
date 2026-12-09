# AI Prompt Log

This file records AI assistance used during development in chronological order. Every generated artifact was reviewed, edited where needed, and verified with automated tests and builds before acceptance.

---

## M0–M4 (Reconstructed From Repository History — 2026-12-08)

> [!NOTE]
> Verbatim chat transcripts from M0–M4 were not archived separately; the entries below honestly reconstruct each milestone's AI-assisted phase from the committed Git history (`52149cf`..`c2e0621`) and `docs/` records rather than fabricating verbatim prompts.

### 1. M0 — Repository Scaffold & Tooling (`52149cf`)
- **Date:** 2026-12-08
- **Tool:** AI Coding Assistant
- **Purpose:** Establish repository layout, Python 3.12 (`pyproject.toml`, `uv.lock`, Ruff, pytest), FastAPI entry skeleton, Vue 3 + TypeScript + Vite scaffold, `.env.example`, `.gitignore`, and documentation templates.
- **Reconstructed task / prompt scope:** Initialize a clean monorepo separating `backend/`, `frontend/`, `docs/`, and `scripts/` with strict linting, no committed secrets, and initial README/submission skeletons.
- **Output used, edited, or rejected:** Reviewed and adjusted configuration (`pyproject.toml` Ruff/pytest paths, `.gitignore` rules) to match local environment.
- **Verification performed:** `uv sync`, `uv run ruff check backend`, `npm run build`.

### 2. M1 — Domain Models, Migrations & Seed Foundation (`731507e`)
- **Date:** 2026-12-08
- **Tool:** AI Coding Assistant
- **Purpose:** Implement SQLAlchemy models (`Member`, `Item`, `Loan`, `Payment`), PostgreSQL check constraints and partial unique index `uq_loans_active_item`, Alembic initial and timestamp-order migrations, deterministic seed script (`seed.py`), and `compose.yml` PostgreSQL service.
- **Reconstructed task / prompt scope:** Model Problem 1 entities using integer paise, UTC timezone-aware timestamps, and strict database constraints, plus deterministic sample data and model/constraint/seed tests.
- **Output used, edited, or rejected:** Edited migration `ee599dc5fc62_enforce_loan_timestamp_order.py` and `docs/m1-m2-business-rule-test-cases.md` after reviewing constraint edge cases.
- **Verification performed:** `uv run alembic upgrade head`, `uv run pytest backend/tests/unit backend/tests/integration backend/tests/seed`.

### 3. M2 — Business Rules & Concurrency-Safe Services (`999f003`)
- **Date:** 2026-12-08
- **Tool:** AI Coding Assistant
- **Purpose:** Implement pure policy functions (`domain/policies.py`), typed domain errors (`domain/errors.py`), injectable UTC `Clock` (`domain/clock.py`), transactional services (`rentals.py`, `maintenance.py`, `members.py`, `payments.py`) with `SELECT ... FOR UPDATE`, and concurrency/boundary tests.
- **Reconstructed task / prompt scope:** Enforce all 7 Problem 1 rules in the backend (48h expiry on reads and writes, 7-day rentals, IST calendar-day late fees capped at ₹200 and replacement value, 3-active-loan cap, ₹100 balance and >14-day overdue blocks, reversible suspension) and prevent concurrent check-out/expiry races.
- **Output used, edited, or rejected:** Refined lock acquisition order (`Item` → `Member` → `Loan`) and post-lock clock capture after testing multi-threaded contention in `test_concurrency.py` (`docs/m2-architecture.md`).
- **Verification performed:** `uv run python backend/tests/prepare_concurrency_database.py`, `uv run pytest backend/tests/unit backend/tests/services backend/tests/integration`.

### 4. M3 — REST API, Error Handling & Test Clock (`694fd1c`)
- **Date:** 2026-12-08
- **Tool:** AI Coding Assistant
- **Purpose:** Expose `/api/v1` FastAPI routers (`members`, `items`, `loans`, `payments`), Pydantic strict schemas, centralized error-envelope exception handlers (`errors.py`), `X-Test-Clock` non-production dependency (`dependencies.py`), CORS validation, and API integration tests.
- **Reconstructed task / prompt scope:** Wire HTTP endpoints to existing services with consistent JSON error envelopes (`403`/`404`/`409`/`422`/`500`), OpenAPI metadata, and request-scoped `X-Test-Clock` restricted to non-production environments (`docs/m3-api-architecture.md`).
- **Output used, edited, or rejected:** Edited schema validation and `X-Test-Clock` production guard (`403`) and documented frontend contract in `docs/m4-frontend-integration.md`.
- **Verification performed:** `uv run pytest backend/tests/api`, `uv run ruff check backend`.

### 5. M4 — Vue 3 Frontend & Integration (`c2e0621`)
- **Date:** 2026-12-08
- **Tool:** AI Coding Assistant
- **Purpose:** Build the Vue 3 + TypeScript + Vite frontend (`DashboardView`, `EquipmentView`, `EquipmentDetailView`, `MembersView`, `MemberDetailView`, `RentalsView`, `PaymentsView`, `OverdueView`), typed API client (`src/api/`), paise/IST formatters, and Vitest + Vue Test Utils tests.
- **Reconstructed task / prompt scope:** Implement all core UI workflows against the live `/api/v1` backend with no mocked data in production builds, client-side stale-response guards, and unit/component test coverage.
- **Output used, edited, or rejected:** Fixed stale pagination/statement request races and decimal paise validation (`views-corrections.test.ts`, `MembersView.test.ts`).
- **Verification performed:** `npm test`, `npm run build`.

---

## M5 (Committed `af10f79`, `d317008`) & M6 (Uncommitted) — 2026-12-09

### 6. Seed Test Isolation & Opening-Balance QA (`af10f79`)
- **Date:** 2026-12-09
- **Tool:** Antigravity (Gemini)
- **Purpose:** Diagnose failing `test_seed_is_idempotent_and_reconciles_data` and reconcile intentional demo opening balances without altering persisted database state or business rules.
- **Prompt summary:** Strict bug-fix and QA task investigating `ItemStatus.UNDER_MAINTENANCE != ItemStatus.CHECKED_OUT` in `backend/tests/seed/test_seed.py` and opening balances (`Ananya ₹150`, `Rohan ₹200`, `Meera ₹50`).
- **Output used, edited, or rejected:** Used as-is (`backend/tests/seed/test_seed.py` updated to isolate seed tests inside the rolled-back transaction and validate `OPENING_BALANCES_PAISE` + maintenance unrentability).
- **Verification performed:** `.\.venv\Scripts\pytest.exe` (115 passed), `.\.venv\Scripts\ruff.exe check backend`.

### 7. Database URL Normalization, Dockerfile, Compose Build, Render Blueprint & CI (`af10f79`, `d317008`)
- **Date:** 2026-12-09
- **Tool:** Antigravity (Gemini)
- **Purpose:** Test `Settings.normalize_database_url` (`postgres://` and `postgresql://` → `postgresql+psycopg://`), configure `backend/Dockerfile` to run `alembic upgrade head` on startup, add `build` configurations to `compose.yml`, update `render.yaml` for Render Free + Neon, add structured JSON logging + `X-Request-ID`, add `scripts/migrate_and_seed.py`, `frontend/vercel.json`, `.github/workflows/ci.yml`, and isolate `ENVIRONMENT` in `test_settings_fail_closed_and_cors_allow_only_configured_origins`.
- **Prompt summary:** Add URL normalization test, replace `backend/Dockerfile` and `render.yaml`, add `compose.yml` build configs, add deployment/observability artifacts, and fix GitHub Actions CI settings isolation (`d317008`).
- **Output used, edited, or rejected:** Reviewed and verified locally before user committed M5 (`af10f79`, `d317008`).
- **Verification performed:** `uv run pytest --cov=app --cov-branch --cov-report=term-missing` (119 passed, 95% coverage), `uv run ruff check backend scripts`, `uv run ruff format --check backend scripts`, `docker compose config --quiet`, `git diff --check`.

### 8. M6 Frontend Redesign Polish, Compose Verification & Documentation Finalization (Uncommitted)
- **Date:** 2026-12-09
- **Tool:** Antigravity (Gemini)
- **Purpose:** Conduct read-only pre-deployment audit and complete targeted frontend UX/accessibility/responsive improvements across all views and `AppModal.vue`, fix `RentalsView.vue` Refresh to reload selected member statements, verify the existing Docker Compose configuration, verify production Vite CSS/API URL bundling, and finalize `README.md`, `SUBMISSION.md`, and `PROMPTS.md`.
- **Prompt summary:** Phase A read-only audit, Phase B frontend completion (`Dashboard`, `Equipment`, `MemberDetail`, `Members`, `Rentals`, `Overdue`, `Payments`, `EquipmentDetail`, `AppModal`, `style.css`), `RentalsView` Refresh fix, Docker Compose verification, and M6 finalization docs & UTF-8 check.
- **Output used, edited, or rejected:** Reviewed and refined after Vitest runs; all M6 changes kept uncommitted for developer review.
- **Verification performed:** `uv run pytest --cov=app --cov-branch --cov-report=term-missing` (119 passed, 95% coverage), `uv run ruff check backend scripts`, `uv run ruff format --check backend scripts`, `npm test -- --run` (47 passed), `npm run build`, `docker compose config --quiet`, `git diff --check`.

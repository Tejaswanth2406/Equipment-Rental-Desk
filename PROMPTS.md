# AI Prompt Log

This file summarizes AI assistance used during development. The author implemented M0–M3 manually over approximately eight hours, using ChatGPT for assistance and running commands in the terminal. The milestone entries distinguish that assistance from the author's implementation and verification work.

---

## M0–M4 — Prompt Summaries (2026-12-08)

### 1. M0 — Repository Scaffold & Tooling (`52149cf`)
- **Date:** 2026-12-08
- **Tool / workflow:** ChatGPT for assistance; implementation and terminal commands by hand.
- **Purpose:** Establish repository layout, Python 3.12 (`pyproject.toml`, `uv.lock`, Ruff, pytest), FastAPI entry skeleton, Vue 3 + TypeScript + Vite scaffold, `.env.example`, `.gitignore`, and documentation templates.
- **Prompt summary:**
  > Set up a clean equipment-rental monorepo with separate `backend/`, `frontend/`, `docs/`, and `scripts/` directories. Scaffold a Python 3.12 FastAPI backend and a Vue 3 + TypeScript + Vite frontend. Add the initial project configuration for dependency management, linting, tests, environment examples, and documentation; keep secrets out of Git.
- **Implementation and assistance:** Manually scaffolded and configured the repository, using ChatGPT for setup guidance and running the tooling in the terminal.
- **Verification performed:** `uv sync`, `uv run ruff check backend`, `npm run build`.

### 2. M1 — Domain Models, Migrations & Seed Foundation (`731507e`)
- **Date:** 2026-12-08
- **Tool / workflow:** ChatGPT for assistance; implementation and terminal commands by hand.
- **Purpose:** Implement SQLAlchemy models (`Member`, `Item`, `Loan`, `Payment`), PostgreSQL check constraints and partial unique index `uq_loans_active_item`, Alembic initial and timestamp-order migrations, deterministic seed script (`seed.py`), and `compose.yml` PostgreSQL service.
- **Prompt summary:**
  > Model the rental domain with SQLAlchemy entities for members, equipment, loans, and payments. Store money as integer paise and timestamps as timezone-aware UTC values. Add PostgreSQL constraints and Alembic migrations for the required invariants, plus deterministic demo seed data and focused model, constraint, migration, and seed tests.
- **Implementation and assistance:** Manually implemented the models, migrations, and seed data, using ChatGPT for assistance with schema and constraint decisions.
- **Verification performed:** `uv run alembic upgrade head`, `uv run pytest backend/tests/unit backend/tests/integration backend/tests/seed`.

### 3. M2 — Business Rules & Concurrency-Safe Services (`999f003`)
- **Date:** 2026-12-08
- **Tool / workflow:** ChatGPT for assistance; implementation and terminal commands by hand.
- **Purpose:** Implement pure policy functions (`domain/policies.py`), typed domain errors (`domain/errors.py`), injectable UTC `Clock` (`domain/clock.py`), transactional services (`rentals.py`, `maintenance.py`, `members.py`, `payments.py`) with `SELECT ... FOR UPDATE`, and concurrency/boundary tests.
- **Prompt summary:**
  > Implement the Problem 1 business rules in domain policies and transactional services: expire reservations after 48 hours, set 7-day rental periods, calculate IST calendar-day late fees with the specified cap, enforce the active-loan and member-eligibility limits, handle returns and payments, and support reversible suspension and maintenance transitions. Use an injectable clock and database row locks to make boundary behavior deterministic and concurrent operations safe. Add focused boundary and concurrency tests.
- **Implementation and assistance:** Manually implemented the domain policies and services, using ChatGPT to help reason through rule boundaries and concurrency behavior.
- **Verification performed:** `uv run python backend/tests/prepare_concurrency_database.py`, `uv run pytest backend/tests/unit backend/tests/services backend/tests/integration`.

### 4. M3 — REST API, Error Handling & Test Clock (`694fd1c`)
- **Date:** 2026-12-08
- **Tool / workflow:** ChatGPT for assistance; implementation and terminal commands by hand.
- **Purpose:** Expose `/api/v1` FastAPI routers (`members`, `items`, `loans`, `payments`), Pydantic strict schemas, centralized error-envelope exception handlers (`errors.py`), `X-Test-Clock` non-production dependency (`dependencies.py`), CORS validation, and API integration tests.
- **Prompt summary:**
  > Expose the rental services through versioned FastAPI routes for members, items, loans, and payments. Add strict request/response schemas, consistent JSON error envelopes, OpenAPI metadata, configured CORS, request IDs, and a test-clock header that is rejected in production. Cover the API contract and error cases with tests.
- **Implementation and assistance:** Manually wired the API routes and schemas, using ChatGPT for assistance with validation, error handling, and the production test-clock guard.
- **Verification performed:** `uv run pytest backend/tests/api`, `uv run ruff check backend`.

### 5. M4 — Vue 3 Frontend & Integration (`c2e0621`)
- **Date:** 2026-12-08
- **Tool:** AI Coding Assistant
- **Purpose:** Build the Vue 3 + TypeScript + Vite frontend (`DashboardView`, `EquipmentView`, `EquipmentDetailView`, `MembersView`, `MemberDetailView`, `RentalsView`, `PaymentsView`, `OverdueView`), typed API client (`src/api/`), paise/IST formatters, and Vitest + Vue Test Utils tests.
- **Prompt summary:**
  > Build the equipment-rental desk UI in Vue 3 and TypeScript with dashboard, equipment, member, rental, payment, and overdue workflows. Connect screens to the `/api/v1` API through a typed client; format dates and integer-paise amounts consistently; handle loading, errors, and empty states; prevent stale requests from replacing newer results; and add component and utility tests. Do not ship mocked production data.
- **Output used, edited, or rejected:** Fixed stale pagination/statement request races and decimal paise validation (`views-corrections.test.ts`, `MembersView.test.ts`).
- **Verification performed:** `npm test`, `npm run build`.

---

## M5–M6 (Committed `af10f79`, `d317008`, `d8eb8e5`) — 2026-12-09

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

### 8. M6 Frontend Redesign Polish, Compose Verification & Documentation Finalization (`d8eb8e5`)
- **Date:** 2026-12-09
- **Tool:** Antigravity (Gemini)
- **Purpose:** Conduct read-only pre-deployment audit and complete targeted frontend UX/accessibility/responsive improvements across all views and `AppModal.vue`, fix `RentalsView.vue` Refresh to reload selected member statements, verify the existing Docker Compose configuration, verify production Vite CSS/API URL bundling, and finalize `README.md`, `SUBMISSION.md`, and `PROMPTS.md`.
- **Prompt summary:** Phase A read-only audit, Phase B frontend completion (`Dashboard`, `Equipment`, `MemberDetail`, `Members`, `Rentals`, `Overdue`, `Payments`, `EquipmentDetail`, `AppModal`, `style.css`), `RentalsView` Refresh fix, Docker Compose verification, and M6 finalization docs & UTF-8 check.
- **Output used, edited, or rejected:** Reviewed and refined after Vitest runs; the frontend and M6 documentation changes were committed as `d8eb8e5`.
- **Verification performed:** `uv run pytest --cov=app --cov-branch --cov-report=term-missing` (119 passed, 95% coverage), `uv run ruff check backend scripts`, `uv run ruff format --check backend scripts`, `npm test -- --run` (47 passed), `npm run build`, `docker compose config --quiet`, `git diff --check`.

### 9. M6 Vercel Deployment Investigation & Documentation Update
- **Date:** 2026-12-09
- **Tool:** Copilot SDK in VS Code
- **Purpose:** Determine why the live Vercel site did not show the committed M6 redesign, using Git/origin state, public deployment metadata, frontend source/build output, live HTML/CSS responses, and browser-applied styles.
- **Prompt summary:** Investigate commit `d8eb8e5`, confirm whether GitHub and Vercel deployed it, inspect the Vite/CSS wiring and live stylesheet, report only verifiable deployment configuration, and make no speculative source or hosting changes. Follow-up request: record the findings in the README and Markdown submission files.
- **Output used, edited, or rejected:** Used verified findings to correct the README deployment status and steps, update the submission write-up and self-assessment, and append this prompt-log entry. No application source or Vercel settings were changed. Vercel dashboard settings and its deployment commit remain unverified because account access was unavailable.
- **Verification performed:** Confirmed local `HEAD` and `origin/main` both resolve to `d8eb8e50b3452617fc9ca87aeaf3360777a8b75f`; GitHub frontend/backend checks succeeded; the live page served the pre-M6 CSS with HTTP 200, while local `dist/index.html` referenced the M6 CSS asset. Documentation-only changes were reviewed; no tests/build were needed.

### 10. Current Vercel Production Verification & Submission Documentation Update
- **Date:** 2026-12-09
- **Tool:** Copilot SDK in VS Code
- **Purpose:** Verify the replacement Vercel URL and current production assets, check the deployed API and CORS behavior, and update the README and submission write-up without claiming access to Vercel's private deployment metadata.
- **Prompt summary:** Update the deployment documentation to the supplied Vercel URL; verify live behavior before changing claims; align the README and submission write-up; and add clearly labeled, representative M0–M4 prompt reconstructions because the original prompts were not retained.
- **Output used, edited, or rejected:** Updated the current Vercel URL and deployment status in `README.md` and `SUBMISSION.md`, removed obsolete claims that the live UI was still pre-M6, and added representative—not verbatim—M0–M4 prompts to this log. Application code and Vercel settings were not changed.
- **Verification performed:** The live Vercel HTML references `/assets/index-DZucMeVN.css` and `/assets/index-kON8bHV5.js`, matching the local production build asset names. The Render health and items endpoints returned HTTP 200, and an API CORS preflight allowed the supplied Vercel origin. `git diff --check` passed. The exact Vercel deployment SHA and dashboard settings remain unverified.

## Post-M6 — Wallet Funding and Fee Payments (2026-12-09)

### 11. Staff Wallet Funding and Wallet-Funded Fee Settlement
- **Tool:** Copilot SDK in VS Code
- **Purpose:** Add wallet top-ups to the payment workflow, use wallet funds to settle outstanding fees, show wallet balances and transaction types, and support wallet amounts above ₹2,000.
- **Prompt summary:** Add a staff payment-section workflow for adding money to a member wallet and using that balance for fee payments. Extend balances beyond ₹2,000, test locally, and update the project documentation.
- **Output used, edited, or rejected:** Implemented wallet top-ups and wallet-funded fee payments with typed transaction records, atomic balance updates, and frontend workflows. Restored the rental-eligibility threshold to the Problem 1 requirement of ₹100 while keeping wallet top-ups above ₹2,000. This is post-M6 work, not an M6 milestone deliverable. The existing app has no authentication or role-based authorization, so the staff workflow is not an authenticated admin-only control.
- **Verification performed:** Backend rental-policy tests, frontend tests, frontend production build, and repository diff checks were run before publication.

## Post-M6 — Vercel Static Deployment Configuration (2026-12-09)

### 12. Explicit Vite Static Build Settings
- **Tool:** Copilot SDK in VS Code
- **Purpose:** Reduce Vercel build auto-detection ambiguity for the Vue/Vite frontend after a reported `FUNCTION_INVOCATION_FAILED` deployment page.
- **Prompt summary:** Diagnose and fix the Vercel deployment issue using repository evidence, make the frontend deployment explicitly static, document the required Vercel project root, and verify the frontend build and tests.
- **Output used, edited, or rejected:** Updated `frontend/vercel.json` to explicitly select Vite, install with `npm ci`, build with `npm run build`, and publish `dist`; updated `README.md` to require Vercel Root Directory `frontend` and clarify that the app has no serverless functions. The configuration and documentation changes were committed and pushed in `3afa992`; no Vercel dashboard changes or deployment verification were made.
- **Verification performed:** `npm run build` succeeded, all 49 frontend tests passed, the Vercel JSON parsed successfully, and the changed-file whitespace check passed. The production URL returned HTTP 200 during investigation; dashboard settings and the failed deployment's runtime logs remain unverified.

### 13. Root-Level Vercel Configuration and CORS Diagnosis
- **Tool:** Copilot SDK in VS Code
- **Purpose:** Diagnose the new production domain's `FUNCTION_INVOCATION_FAILED` and its frontend-to-API CORS issue.
- **Prompt summary:** Inspect the supplied Vercel deployment and domain, identify why the deployed app is failing, and make the repository's deployment setup work when Vercel uses the repository root.
- **Output used, edited, or rejected:** Added a root `vercel.json` that explicitly builds `frontend/` and publishes its static `dist` output, preventing root-level Python auto-detection; updated `README.md` with the current Vercel domain and the required Render CORS origin. No Vercel or Render dashboard settings were changed.
- **Verification performed:** Root-level frontend build succeeded and all 49 frontend tests passed; the root Vercel config parsed as JSON and changed-file whitespace checks passed. The current domain returned HTTP 500 with `FUNCTION_INVOCATION_FAILED`; its deployment URL redirects to Vercel login. Render CORS preflight returned HTTP 400 for the new domain and HTTP 200 for the previous alpha domain.

### 14. Docker Compose Frontend and Backend Connectivity Check
- **Tool:** Copilot SDK in VS Code
- **Purpose:** Verify that the Docker Compose frontend is correctly configured to call the backend and that the local services are healthy.
- **Prompt summary:** Check the frontend/backend connection with Docker, including service health, API URL configuration, API reachability, and CORS.
- **Output used, edited, or rejected:** Inspected Compose and container configuration and verified the running stack. No Docker or application configuration changes were needed.
- **Verification performed:** `docker compose config --quiet` passed; the database, backend, and frontend containers were healthy. The Docker UI at `http://127.0.0.1:8080` rendered live dashboard data; its bundle uses `http://127.0.0.1:8000/api/v1`; backend health and items endpoints returned HTTP 200; CORS preflight for `http://localhost:8080` returned HTTP 200 with the expected allow-origin.

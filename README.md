# Equipment Rental Desk

A community equipment rental management system. The backend provides a
versioned FastAPI demonstration API backed by PostgreSQL.

## Live links

Deployment is planned for M5; no live application is available yet.

## Tech stack

- Python 3.12, FastAPI, and Pydantic
- SQLAlchemy and PostgreSQL, with Alembic migrations
- Pytest, HTTPX, and Ruff
- Vue 3, TypeScript, Vite, and Vue Router
- Vitest, Vue Test Utils, and jsdom for frontend testing

## Architecture

The backend separates HTTP, service, and domain responsibilities:

- `backend/app/api/` contains routers, request/response schemas, dependency
  injection, and centralized exception mapping.
- `backend/app/services/` owns database transactions and coordinates rental,
  payment, member, and maintenance operations.
- `backend/app/domain/` holds reusable business rules, typed errors, and the
  injectable UTC clock.

Routers validate requests and call services; they do not contain SQLAlchemy
queries or rental business rules. See
[docs/m2-architecture.md](./docs/m2-architecture.md) for M2 domain and
transaction decisions and [docs/m3-api-architecture.md](./docs/m3-api-architecture.md)
for the API contract.

### Frontend

The Vue application is located in `frontend/`.

- `src/api/` contains typed API clients and centralized HTTP error handling.
- `src/components/` contains reusable UI components.
- `src/router/` defines application navigation and lazy-loaded views.
- `src/views/` contains dashboard, equipment, member, rental, payment, and overdue pages.
- `src/types/` defines frontend representations of backend API data.
- `src/utils/` contains currency, date, and status formatting helpers.

The frontend communicates with the FastAPI backend through `/api/v1`.
The API base URL is configured using `VITE_API_BASE_URL`.
Money is represented as integer paise in API data and formatted as rupees
for display.

## Running locally

1. Install dependencies with `uv sync`.
2. Copy `.env.example` to `.env`. Set `DATABASE_URL` to a local PostgreSQL URL.
   The application requires this value and fails configuration validation if
   it is missing. Do not commit `.env`.
3. Keep `ENVIRONMENT=development` for local work. Configure `CORS_ORIGINS` as a
   JSON array of exact browser origins; the example allows the standard local
   Vue development origins. The API does not allow credentials through CORS.
   `APP_NAME` and `LOG_LEVEL` are optional application settings.
   `POSTGRES_PASSWORD` is only a placeholder for local PostgreSQL setup; the
   backend reads connection credentials from `DATABASE_URL`.
4. Ensure PostgreSQL is running and apply migrations from the project root:

   ```powershell
   uv run alembic upgrade head
   ```

5. Start the API:

   ```powershell
   uv run uvicorn app.main:app --app-dir backend --reload
   ```

The API base URL is `http://127.0.0.1:8000`; Swagger UI is at
`http://127.0.0.1:8000/docs`, OpenAPI at
`http://127.0.0.1:8000/openapi.json`, and the process health check at
`http://127.0.0.1:8000/health`.

### Start the frontend

Open another terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server normally runs at `http://localhost:5173`.
The frontend API URL can be configured in `frontend/.env` using
`VITE_API_BASE_URL`. The frontend example configuration is in
`frontend/.env.example`.

## 5a. Deployment

Deployment configuration is planned for M5. No live application is available yet.

## Running tests and coverage

Tests require local PostgreSQL. Regular database tests roll back changes to
the local `equipment_rental` development database. PostgreSQL concurrency
tests use the separate `equipment_rental_m2_test` database. Prepare that
database from the project root using local development credentials:

```powershell
$env:PYTHONPATH = 'backend'
uv run python backend\tests\prepare_concurrency_database.py
```

The setup script creates the test database only if missing and applies the
existing Alembic migrations; it does not drop databases or use `create_all()`.

```powershell
uv run pytest backend\tests\api -v
uv run pytest -q
uv run pytest --cov=app --cov-branch --cov-report=term-missing
uv run ruff check backend
uv run ruff format --check backend
uv run alembic heads
uv run alembic current
uv run alembic check
```

### Frontend verification

From the `frontend/` directory:

```powershell
npm test
npm run build
```

The test command runs the Vitest suite. The build command runs Vue TypeScript
checking followed by the Vite production build.

## API overview

All business endpoints are under `/api/v1`:

- `/members`: create, list, retrieve, update profile, suspend/reactivate, and
  read member statements
- `/items`: create, list/search/filter, retrieve, update, reserve, check out an
  item's active reservation, and enter/release maintenance
- `/loans`: return, cancel reservations, and list overdue loans
- `/members/{member_id}/payments`: record a payment

Item and member lists accept bounded `limit` and `offset` query parameters.
Item listing also supports name search, exact category, and `available_only`
filters. Lists are JSON arrays without total-count metadata. Statements return
all loan and payment history without pagination.

The API is unauthenticated and is intended for demonstration and review only.
Reservation, checkout, and cancellation requests accept a client-supplied
`member_id`; this value is not proof of identity and must not be trusted as
authorization in a public deployment. The complete request/response contract
and examples are in [docs/m3-api-architecture.md](./docs/m3-api-architecture.md).

`X-Test-Clock` accepts a timezone-aware ISO 8601 timestamp only when
`ENVIRONMENT` is `development` or `test`; it is rejected otherwise. The
timestamp is normalized to UTC and applied to that request only.

## Business rules and assumptions

M2 business-rule decisions are described in
[docs/m2-architecture.md](./docs/m2-architecture.md). Important boundaries:

1. A reservation expires at exactly 48 hours
   (`now >= reserved_at + 48 hours`).
2. A return after its due instant incurs at least one late-fee day. Fees count
   IST calendar-date boundaries, not elapsed 24-hour periods. Fees are ₹10 per
   day, capped at ₹200 and the item's replacement value.
3. Exactly 14 days overdue is allowed; more than 14 days blocks new rentals.
4. An item becomes overdue when UTC time is strictly later than `due_at`.
   Overdue is derived from the checked-out loan, not stored as a status.
5. Returning an item under maintenance leaves it under maintenance until staff
   releases it.
6. Monetary values are integer paise. Timestamps are stored and returned in
   UTC; client applications should convert them to IST for display.

Bulk reservation expiration selects candidates at or beyond the 48-hour
cutoff, rechecks them under locks, and commits each item independently.
Payment timestamps are captured after acquiring the member lock.

## Error handling and logging

API errors use a consistent JSON envelope with a stable error code and a
human-readable message. Validation errors return HTTP 422; missing resources
return 404; ownership failures return 403; business conflicts return 409.
Unexpected errors are logged server-side and return a sanitized HTTP 500
response. Request logs include method, path, status, and elapsed time, not
request bodies.

## Reviewer aids

- [M2 architecture and business rules](./docs/m2-architecture.md)
- [M3 API architecture and contract examples](./docs/m3-api-architecture.md)
- [M1–M2 business-rule test cases](./docs/m1-m2-business-rule-test-cases.md)
- [M4 frontend integration handover](./docs/m4-frontend-integration.md)
- Run `uv run pytest backend\tests\api -v` for the HTTP API tests.
- Open `/docs` and `/openapi.json` while the local backend is running.

## Known limitations

The API has no authentication or authorization. Client-supplied member IDs
must not be treated as verified identities. List responses have no total-count
metadata, and member statements return unpaginated histories; paginate these
contracts before using large datasets. Request note/condition text also has no
explicit API length bound, and the application has no global request-body size
limit. Dashboard summary counts use only the first 100 records returned by
available list endpoints because the API does not provide aggregate totals.
Deployment remains planned for M5.

## AI and third-party usage

AI assistance and third-party dependencies are disclosed in the project
submission materials.

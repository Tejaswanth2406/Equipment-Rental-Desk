# Equipment Rental Desk

A community equipment rental management system.

## Live links

Pending deployment in M5.

## Tech stack

Pending completion of the M0 scaffold.

## Architecture

M2 keeps domain policy independent of FastAPI. `backend/app/domain/` contains the
injectable UTC clock, domain errors, eligibility rules, state-transition rules,
and paise-based fee calculation. `backend/app/services/` provides rental,
payment, member, and maintenance operations over the existing SQLAlchemy models.
M2 does not add HTTP endpoints or frontend behavior; M3 will call these services.

## Running locally

Setup instructions will be added after the application structure is finalized.

## 5a. Deployment

Deployment instructions will be added in M5.

## Running tests and coverage

The tests require local PostgreSQL. The M1 and service tests use
rollback-isolated transactions against the local `equipment_rental` development
database. Concurrency tests use a separate `equipment_rental_m2_test` database.
Prepare it from the project root using the development database credentials:

```powershell
$env:PYTHONPATH = 'backend'
uv run python backend\tests\prepare_concurrency_database.py
```

The setup script creates the test database only if missing and applies the
existing Alembic migrations; it does not drop databases or use `create_all()`.

```powershell
uv run pytest -q
uv run pytest --cov=app --cov-branch --cov-report=term-missing
uv run ruff check backend
uv run ruff format --check backend
uv run alembic check
```

## API overview

API documentation will be added in M3.

## Business rules and assumptions

M2 business-rule decisions and transaction behavior are described in
[docs/m2-architecture.md](./docs/m2-architecture.md). The following numbered
assumptions make the assignment's unspecified time boundaries explicit:

1. A reservation expires at the exact 48-hour boundary (`now >= reserved_at + 48 hours`).
2. A return after its due instant incurs at least one late-fee day. The fee
   counts IST calendar-date boundaries between the due and return timestamps;
   it does not round elapsed time up to 24-hour periods. For example, a return
   24 hours and 1 minute after the due instant costs ₹10 if the due and return
   timestamps fall on consecutive IST dates.
3. The 14-day eligibility restriction is a strict elapsed-time boundary:
   exactly 14 days overdue is allowed; any amount beyond 14 days is blocked.
4. An item becomes overdue when the UTC clock is strictly later than `due_at`.
   Overdue is derived from the checked-out loan and is not stored as a separate status.
5. Returning a checked-out item under maintenance leaves it under maintenance
   until staff releases it.

Bulk reservation expiry selects only RESERVED loans at or before the
48-hour cutoff, then rechecks each candidate under locks in its own
transaction. Payment timestamps are captured after acquiring the member lock.

## Error handling and logging

M2 services raise typed domain exceptions and emit operation-level logs without
logging member names or credentials. Mapping domain errors to HTTP responses is
deferred to M3.

## Reviewer aids

Pending completion.

## Known limitations

M2 provides the domain/service layer only. HTTP CRUD endpoints, API-level
validation and error mapping, UI, and deployment remain future milestones.

## AI and third-party usage

AI assistance and third-party dependencies will be disclosed here.

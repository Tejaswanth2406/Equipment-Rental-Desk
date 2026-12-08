# Equipment Rental Desk — Problem 1: Equipment Rental Desk

A community equipment rental management system that manages members, equipment inventory, reservations, seven-day loans, returns, overdue fees, payments, and equipment maintenance.

## 2. Live links

| Resource | Link | Status |
|---|---|---|
| GitHub repository | https://github.com/Tejaswanth2406/Equipment-Rental-Desk | Repository created |
| Live UI | Not available | Planned for M4–M5 |
| API base URL | Not available | Planned for M3–M5 |
| API documentation | Not available | Planned for M3 |

No hosted application or test credentials are available at the M2 stage. Authentication has not been implemented.

## 3. Tech stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend language | Python 3.12 | Business logic and backend services |
| Backend framework | FastAPI | REST API, planned for M3 |
| Frontend | Vue 3, TypeScript, Vite | Web interface, planned for M4 |
| Database | PostgreSQL | Persistent relational storage |
| ORM | SQLAlchemy | Database models and transactions |
| Migrations | Alembic | Version-controlled schema migrations |
| Validation | Pydantic | API request and response validation |
| Testing | pytest | Unit, service, and integration tests |
| HTTP testing | HTTPX | Planned API-level testing |
| Coverage | pytest-cov | Branch-aware test coverage |
| Code quality | Ruff | Linting and formatting |
| Containerization | Docker | Planned application packaging |
| Backend hosting | Render | Planned deployment |
| Frontend hosting | Vercel | Planned deployment |

The selected Python, FastAPI, Vue, TypeScript, and PostgreSQL technologies follow the recommended choices in the assignment. No non-recommended technology choice requires additional justification.

## 4. Architecture

### Component architecture

```text
                  Equipment Rental Desk
                           |
              +------------+------------+
              |                         |
        Vue Frontend              FastAPI Backend
           (M4)                       (M3)
                                         |
                                  Request Validation
                                         |
                                   Service Layer
                                         |
                                   Domain Layer
                                         |
                                  SQLAlchemy ORM
                                         |
                                     PostgreSQL
                                         |
                                  Alembic Migrations
```

At M2, the implemented application covers the domain, service, and persistence interactions. FastAPI routing and frontend integration are future milestones.

### Backend folder structure

```text
backend/
├── app/
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── clock.py
│   │   ├── errors.py
│   │   └── policies.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── _shared.py
│   │   ├── maintenance.py
│   │   ├── members.py
│   │   ├── payments.py
│   │   └── rentals.py
│   │
│   └── main.py
│
├── tests/
│   ├── integration/
│   │   ├── conftest.py
│   │   └── test_concurrency.py
│   ├── services/
│   ├── unit/
│   │   └── test_domain_policies.py
│   ├── conftest.py
│   └── prepare_concurrency_database.py
│
└── migrations/

frontend/
└── src/
    └── App.vue

docs/
├── m1-m2-business-rule-test-cases.md
└── m2-architecture.md
```

### Folder responsibilities

| Location | Responsibility |
|---|---|
| `backend/app/domain/` | Domain policies, time abstraction, state transitions, and domain exceptions |
| `backend/app/services/` | Rental, member, payment, and maintenance operations |
| `backend/tests/unit/` | Unit tests for domain policies and business-rule boundaries |
| `backend/tests/services/` | Tests for business operations and service behavior |
| `backend/tests/integration/` | PostgreSQL integration and concurrency tests |
| `backend/migrations/` | Alembic database migrations |
| `frontend/` | Vue frontend, with user workflows planned for M4 |
| `docs/` | Architecture decisions and business-rule test cases |

### Business-rule placement

Business rules are separated from HTTP handling.

- `backend/app/domain/` contains reusable policies, the injectable clock, and typed domain errors.
- `backend/app/services/` coordinates business operations, database transactions, and locking.
- SQLAlchemy models and PostgreSQL migrations provide persistence.

The service layer is designed to be called by the future API without moving business rules into route handlers or frontend components.

## 5. Running locally

### Prerequisites

- Python 3.12
- PostgreSQL
- Git
- `uv` Python package manager
- Node.js and npm for the frontend milestone
- Docker Desktop for planned containerized workflows

The current M2 backend verification uses Python 3.12 and PostgreSQL.

### Clone the repository

```powershell
git clone https://github.com/Tejaswanth2406/Equipment-Rental-Desk.git
cd Equipment-Rental-Desk
```

### Install Python dependencies

```powershell
uv sync
```

### Configure environment variables

Create the local environment file:

```powershell
Copy-Item .env.example .env
```

The committed `.env.example` contains:

```dotenv
APP_NAME=Equipment Rental Desk API
ENVIRONMENT=development
LOG_LEVEL=INFO

DATABASE_URL=postgresql+psycopg://rental_user:replace_with_a_local_password@localhost:5432/equipment_rental

POSTGRES_PASSWORD=replace_with_a_local_password
```

| Variable | Purpose |
|---|---|
| `APP_NAME` | Application name |
| `ENVIRONMENT` | Application environment |
| `LOG_LEVEL` | Logging level |
| `DATABASE_URL` | PostgreSQL connection URL |
| `POSTGRES_PASSWORD` | PostgreSQL password configuration |

Replace the placeholder password with a local development password. Keep the password in `DATABASE_URL` consistent with the PostgreSQL user's configured password.

The `.env` file is local configuration and must not be committed. `.env.example` contains placeholders, not real credentials.

### Prepare the development database

Create a PostgreSQL database named:

```text
equipment_rental
```

Ensure the PostgreSQL user and password match the local environment configuration.

Apply the database migrations:

```powershell
$env:PYTHONPATH = "backend"
uv run alembic upgrade head
```

Verify the migration state:

```powershell
uv run alembic current
uv run alembic heads
uv run alembic check
```

### Prepare the concurrency test database

Concurrency tests use a separate PostgreSQL database:

```text
equipment_rental_m2_test
```

Prepare it with:

```powershell
$env:PYTHONPATH = "backend"
uv run python backend/tests/prepare_concurrency_database.py
```

The preparation script applies Alembic migrations to the dedicated test database. It does not drop existing databases or replace migrations with `create_all()`.

### Run the M2 test suite

Run all tests:

```powershell
uv run pytest -q
```

Run branch-aware coverage:

```powershell
uv run pytest --cov=app --cov-branch --cov-report=term-missing
```

Run individual test groups:

```powershell
uv run pytest backend/tests/unit -v
uv run pytest backend/tests/services -v
uv run pytest backend/tests/integration -v
```

Run linting and formatting checks:

```powershell
uv run ruff check backend
uv run ruff format --check backend
```

Verify migrations:

```powershell
uv run alembic check
```

### Backend and frontend startup

M2 implements the domain and service layers. The complete REST API and frontend workflows are not yet available.

The backend application startup command, frontend development command, and one-command Docker Compose startup will be documented after their respective implementation and verification in M3, M4, and M5.

## 5a. Deployment

Deployment is not implemented at M2.

The planned deployment configuration is:

| Component | Planned configuration |
|---|---|
| Backend | Render |
| Frontend | Vercel |
| Database | Hosted PostgreSQL |
| Application packaging | Docker |
| Local orchestration | Docker Compose |
| CI | GitHub Actions |

The deployment milestone will include:

1. Backend Dockerfile.
2. Frontend build and deployment configuration.
3. Docker Compose for local backend, database, and frontend startup.
4. PostgreSQL hosting configuration.
5. Alembic migration and seed script.
6. Render provider configuration.
7. Vercel configuration and frontend API base URL.
8. CORS configuration.
9. Health endpoint.
10. CI workflow for automated tests.

Provider-dashboard steps, redeployment instructions, hosted database migration, and re-seeding instructions will be documented after the deployment has been completed and tested.

No live deployment URL is claimed at this stage.

## 6. Running tests and coverage

### Test commands

Complete test suite:

```powershell
uv run pytest -q
```

Branch-aware coverage:

```powershell
uv run pytest --cov=app --cov-branch --cov-report=term-missing
```

Linting:

```powershell
uv run ruff check backend
```

Formatting:

```powershell
uv run ruff format --check backend
```

Migration verification:

```powershell
uv run alembic check
```

### M2 verification results

The latest recorded M2 verification run produced:

| Verification | Result |
|---|---:|
| Automated tests | 85 passed |
| Overall branch-aware coverage | 91% |
| Ruff lint | Passed |
| Ruff format check | Passed |
| Alembic migration check | Passed |
| PostgreSQL concurrency tests | 11 passed |

### Coverage details

The recorded branch-aware coverage run included 625 statements and 130 branches.

| Module | Coverage |
|---|---:|
| Domain policies | 99% |
| Shared service helpers | 78% |
| Maintenance service | 90% |
| Rental service | 86% |
| Payment service | 100% |
| Member service | 100% |
| Seed module | 85% |
| Overall application | 91% |

The domain policies and service modules contain the business-rule implementation. The individual percentages above are reported from the recorded M2 run; no separate aggregate business-rules percentage is claimed.

### What is covered

- Item state-transition policies.
- Reservation expiration at the 48-hour boundary.
- Reservation expiration during relevant operations.
- Seven-day loan period.
- Late-fee calculation and fee cap.
- Replacement-value fee restriction.
- Maximum three active loans.
- Member balance eligibility.
- Overdue-loan eligibility restrictions.
- Suspended-member restrictions.
- Checkout and return validation.
- Payment validation and balance updates.
- Maintenance operations.
- Transaction rollback.
- PostgreSQL concurrency and row-locking scenarios.
- UTC and IST boundary behavior.

### What is not covered yet

- HTTP API-level tests: REST endpoints are an M3 task.
- Frontend interaction tests: UI workflows are an M4 task.
- Browser-based end-to-end tests: frontend integration is not complete.
- Hosted application tests: deployment is an M5 task.

The coverage figures are from the M2 verification run. A final coverage report must be generated and committed before submission.

## 7. API overview

The REST API is planned for M3. No completed HTTP endpoints are claimed in the current M2 implementation.

The following table describes the intended API surface from Problem 1:

| Method | Planned path | Purpose |
|---|---|---|
| GET | `/members` | List members |
| POST | `/members` | Create a member |
| GET | `/members/{id}` | Retrieve member details |
| PUT/PATCH | `/members/{id}` | Update member information or status |
| GET | `/items` | List and filter equipment |
| POST | `/items` | Create an equipment item |
| GET | `/items/{id}` | Retrieve equipment details |
| PUT/PATCH | `/items/{id}` | Update equipment information |
| POST | `/items/{id}/reserve` | Reserve an available item |
| POST | `/loans/{id}/checkout` | Check out a reservation |
| POST | `/loans/{id}/return` | Return a checked-out item |
| POST | `/loans/{id}/cancel` | Cancel a reservation |
| POST | `/members/{id}/payments` | Record a member payment |
| GET | `/loans/overdue` | List overdue loans |
| GET | `/members/{id}/statement` | Retrieve loans, fees, payments, and balance |

These are proposed routes, not implemented endpoints. Request schemas, response formats, pagination, and HTTP error codes will be documented when M3 is implemented.

FastAPI OpenAPI documentation will be available after the API routes are implemented.

## 8. Business rules and assumptions

The following maps the Problem 1 requirements to the M2 implementation.

| Problem 1 rule | Enforcement location | Relevant tests |
|---|---|---|
| Item state transitions | `domain/policies.py`, `services/rentals.py` | `test_domain_policies.py`, rental service tests |
| Reservation expires after 48 hours | `domain/clock.py`, `services/rentals.py` | Reservation boundary and expiry tests |
| Expiry enforced during reads and writes | `services/rentals.py` | Rental service and integration tests |
| Seven-day loan period | `services/rentals.py` | Rental service tests |
| ₹10 late fee per calendar day | Domain fee policy, `services/rentals.py` | Fee calculation boundary tests |
| ₹200 maximum fee per loan | Domain fee policy | Fee cap tests |
| Fee cannot exceed replacement value | Domain fee policy | Replacement-value tests |
| Maximum three active loans | Member eligibility policy, `services/rentals.py` | Eligibility and rental tests |
| Balance greater than ₹100 blocks borrowing | Member eligibility policy | Balance boundary tests |
| More than 14 days overdue blocks borrowing | Member eligibility policy | Overdue eligibility tests |
| Return requires checked-out loan | `services/rentals.py` | Return validation tests |
| Return records fee and updates balance | `services/rentals.py` | Return and account-operation tests |
| Suspended members cannot transact | `services/members.py`, eligibility policy | Member service tests |
| Suspension is reversible | `services/members.py` | Member service tests |
| Payments cannot exceed balance | `services/payments.py` | Payment validation tests |
| Maintenance overrides availability | `services/maintenance.py` | Maintenance and concurrency tests |

### Assumptions

**1. Reservation expiration**

A reservation expires at exactly 48 hours:

`now >= reserved_at + 48 hours`

The item can be made available again after expiry is enforced.

**2. Late-fee calendar days**

The fee uses IST calendar-date boundaries rather than rounding elapsed late hours into 24-hour blocks.

A return after the due instant incurs at least one fee day. For example, a return 24 hours and 1 minute after the due instant costs ₹10 when the due and return instants fall on consecutive IST calendar dates.

**3. Fourteen-day eligibility boundary**

A member is blocked only when a loan is overdue by strictly more than 14 elapsed days. Exactly 14 days does not trigger the restriction.

**4. Overdue status**

Overdue is computed dynamically when the current UTC time is strictly later than `due_at`. It is not maintained as a separate persisted item state.

**5. Maintenance and returns**

A checked-out loan remains active while its item is under maintenance. Returning the item does not automatically clear its maintenance status. Staff must explicitly release it from maintenance.

**6. Monetary representation**

All money values use integer paise. Floating-point arithmetic is not used for balances, payments, fees, or replacement values.

**7. Timestamp representation**

Timestamps are stored and processed in UTC. IST is used for calendar-day late-fee calculations.

**8. Transaction and locking order**

State-changing operations that need multiple records acquire locks in item, member, then loan order. Bulk reservation expiry uses independent per-item transactions and rechecks candidates after acquiring the required locks.

**9. Reservation expiry history**

Expired reservations are committed independently before a subsequent operation is rejected. This preserves expiry history even if the later operation fails.

Further implementation details and concurrency decisions are documented in `docs/m2-architecture.md`.

## 9. Error handling and logging

### Domain errors

Typed domain exceptions are defined in:

`backend/app/domain/errors.py`

The domain error layer distinguishes invalid business operations from successful service execution.

Examples include:

- Invalid item state transitions.
- Member borrowing restrictions.
- Conflicting reservations or active loans.
- Invalid return operations.
- Payment validation failures.
- Maintenance operation conflicts.

The service layer raises domain exceptions instead of depending on HTTP response codes.

### Transaction handling

State-changing service operations use explicit transaction boundaries.

Database changes are rolled back when an operation fails. PostgreSQL row-level locks are used to serialize conflicting operations and protect business-rule invariants.

### Logging

Operation-level logs are used for service observability.

Sensitive member information, credentials, and database passwords must not be written to logs.

### Pending API error handling

The following will be implemented in M3:

- Consistent HTTP error-response structure.
- Validation errors mapped to appropriate client responses.
- Domain exceptions mapped to predictable HTTP status codes.
- Unexpected exceptions handled without exposing stack traces.
- Request and correlation identifiers.
- Request-level logging.

Hosted log access is not available because deployment has not been completed.

## 10. Reviewer aids

### Test clock

The domain layer provides an injectable clock in:

`backend/app/domain/clock.py`

Tests can supply controlled timestamps to verify reservation expiry, overdue status, eligibility restrictions, and late-fee calculations without waiting for real time to pass.

A reviewer-facing HTTP clock override is not yet exposed. An option such as `X-Test-Clock` will be considered during M3 and documented once implemented.

### Database preparation

Development database:

`equipment_rental`

Concurrency test database:

`equipment_rental_m2_test`

Prepare the concurrency database:

```powershell
$env:PYTHONPATH = "backend"
uv run python backend/tests/prepare_concurrency_database.py
```

Migrations are applied through Alembic.

### Documentation

- `docs/m2-architecture.md` — architecture, transactions, locking, and concurrency decisions.
- `docs/m1-m2-business-rule-test-cases.md` — business-rule scenarios, boundary cases, and test coverage.

### Verification commands

```powershell
uv run pytest -q
uv run pytest --cov=app --cov-branch --cov-report=term-missing
uv run ruff check backend
uv run ruff format --check backend
uv run alembic check
```

The seed module exists in the current project, but the final reviewer-facing seed procedure and sample-data workflow must be verified and documented before submission.

## 11. Known limitations

The following items remain incomplete at M2:

1. FastAPI REST endpoints and HTTP request validation.
2. API error-response mapping and request-level logging.
3. Vue frontend workflows for equipment and members.
4. Frontend integration with the backend API.
5. Reviewer-facing HTTP test-clock override.
6. Dockerfiles and Docker Compose application startup.
7. Hosting provider configuration and public deployment.
8. Migration-and-seed deployment script.
9. Hosted seed data and health endpoint.
10. CI workflow for automated tests.
11. API-level and browser end-to-end tests.
12. Final committed coverage report.
13. `SUBMISSION.md` and complete `PROMPTS.md`.
14. Final `v1.0` tag.

The current M2 verification establishes the tested domain and service behavior. It does not establish that the complete API, UI, or hosted product is finished.

## 12. AI and third-party usage

**AI assistant:** ChatGPT.

AI assistance has been used for:

- Understanding and breaking down the assignment requirements.
- Architecture and milestone planning.
- Discussing domain policies and business-rule edge cases.
- Reviewing service-layer organization and transaction behavior.
- Debugging and interpreting test results.
- Reviewing PostgreSQL concurrency test strategies.
- Documentation drafting and refinement.

The developer is responsible for reviewing, testing, understanding, and being able to explain the submitted implementation.

**Prompt log:** `PROMPTS.md` will contain the chronological record of prompts given to AI assistants during development, with the tool name and whether the response was used as-is, edited, or rejected. It must be completed before final submission.

**Third-party dependencies:** Python dependencies are declared in `pyproject.toml` and the corresponding lock file. Frontend and deployment dependencies will be documented when those milestones are implemented.
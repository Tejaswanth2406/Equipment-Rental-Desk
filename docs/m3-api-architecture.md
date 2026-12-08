# M3 API Architecture

## Purpose and boundaries

M3 exposes the existing equipment-rental services through a versioned FastAPI
HTTP API. Routers perform request validation, invoke a service, and serialize a
response. They do not issue SQLAlchemy queries, open transactions, calculate
fees, or implement eligibility and state-transition rules.

`backend/app/api/` contains the API layer:

- `dependencies.py` provides the configured session factory, request clock,
  and request-scoped service instances.
- `schemas.py` defines Pydantic request and response contracts.
- `errors.py` maps validation, domain, HTTP, and unexpected errors to a
  consistent response format.
- `routers/` groups member, item, loan, and payment endpoints.

Services continue to own their transaction scopes using the configured
`SessionLocal` factory. The API dependency constructs service instances for
each request and injects the factory; it does not wrap service calls in a
second transaction or close a session it does not own. Each service operation
continues to open and close its own transaction using its existing
`sessionmaker.begin()` boundary.

## Endpoint map

All business routes are prefixed with `/api/v1`.

| Method | Path | Service operation |
|---|---|---|
| `POST` | `/members` | `MemberService.create_member` |
| `GET` | `/members` | `MemberService.list_members` |
| `GET` | `/members/{member_id}` | `MemberService.get_member` |
| `PATCH` | `/members/{member_id}` | `MemberService.update_profile` |
| `POST` | `/members/{member_id}/suspend` | `MemberService.suspend` |
| `POST` | `/members/{member_id}/reactivate` | `MemberService.reactivate` |
| `GET` | `/members/{member_id}/statement` | `MemberService.get_statement` |
| `POST` | `/members/{member_id}/payments` | `PaymentService.record_payment` |
| `POST` | `/items` | `RentalService.create_item` |
| `GET` | `/items` | `RentalService.list_items` |
| `GET` | `/items/{item_id}` | `RentalService.get_item` |
| `PATCH` | `/items/{item_id}` | `RentalService.update_item` |
| `POST` | `/items/{item_id}/reserve` | `RentalService.reserve` |
| `POST` | `/items/{item_id}/checkout` | `RentalService.checkout_item` |
| `POST` | `/items/{item_id}/maintenance` | `MaintenanceService.place_under_maintenance` |
| `DELETE` | `/items/{item_id}/maintenance` | `MaintenanceService.release_maintenance` |
| `POST` | `/loans/{loan_id}/return` | `RentalService.return_loan` |
| `POST` | `/loans/{loan_id}/cancel` | `RentalService.cancel_reservation` |
| `GET` | `/loans/overdue` | `RentalService.overdue_loans` |

`GET /health` is a process health endpoint. FastAPI publishes the interactive
reference at `/docs` and the schema at `/openapi.json`.

### Editable fields and server-controlled state

Member creation accepts `name` and an E.164-style `phone` (optional leading
`+`, followed by 7–15 digits, with no internal separators); the service sets
the join time, ACTIVE status, and zero balance. Member profile updates accept
only `name` and `phone`. Suspension and reactivation use their existing
dedicated service operations.

Item creation accepts `name`, `category`, positive integer
`replacement_value_paise`, and optional `condition_note`; the service sets the
item AVAILABLE. Item updates accept only those descriptive fields. The
ordinary item endpoint cannot change availability, reservation/checkout
state, or maintenance state.

The item list supports case-insensitive search over item names, an exact
category filter, an optional `available_only` filter, and bounded pagination
(`limit` 1–100 with a zero-based `offset`). Member listing supports the same
bounded pagination.

### Member statements

A statement contains the member record and current outstanding balance, rental
history with the corresponding item details and a derived overdue flag,
payment history, and current eligibility restriction reasons. Loan status
remains the persisted status; overdue is computed using the injected clock.
Money remains integer paise throughout.

Statement history currently returns all loans and payments for the member in a
single response; it does not yet support pagination. This is suitable for the
current demonstration dataset, but should be paginated before use with large
histories.

## Request and response examples

Create a member:

```http
POST /api/v1/members
Content-Type: application/json

{
  "name": "Asha Rao",
  "phone": "+919876543210"
}
```

The `201 Created` response uses the `MemberRead` schema:

```json
{
  "id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
  "name": "Asha Rao",
  "phone": "+919876543210",
  "joined_at": "2025-01-01T10:00:00Z",
  "status": "ACTIVE",
  "fee_balance_paise": 0
}
```

Retrieve an item:

```http
GET /api/v1/items/55a835bb-e7d4-40d0-b729-1d6e8966b0bd
```

The `200 OK` response uses `ItemRead`:

```json
{
  "id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
  "name": "Cordless Drill",
  "category": "Tools",
  "replacement_value_paise": 50000,
  "condition_note": "Good",
  "status": "AVAILABLE"
}
```

List a page of matching items:

```http
GET /api/v1/items?search=drill&category=Tools&available_only=true&limit=1&offset=0
```

The response is a JSON array of `ItemRead` objects. The current contract does
not include total-count or page metadata:

```json
[
  {
    "id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
    "name": "Cordless Drill",
    "category": "Tools",
    "replacement_value_paise": 50000,
    "condition_note": "Good",
    "status": "AVAILABLE"
  }
]
```

Reserve an item:

```http
POST /api/v1/items/55a835bb-e7d4-40d0-b729-1d6e8966b0bd/reserve
Content-Type: application/json

{
  "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971"
}
```

The `201 Created` response uses `LoanRead`, with `status` set to `RESERVED`:

```json
{
  "id": "a9ef973c-b2a7-46aa-90a0-70cb02e8e473",
  "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
  "item_id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
  "status": "RESERVED",
  "reserved_at": "2025-01-01T10:00:00Z",
  "checked_out_at": null,
  "due_at": null,
  "returned_at": null,
  "fee_charged_paise": 0
}
```

Checkout uses the same `member_id` request body at
`POST /api/v1/items/{item_id}/checkout`; the `200 OK` response is the same
`LoanRead` record after transition to `CHECKED_OUT`:

```json
{
  "id": "a9ef973c-b2a7-46aa-90a0-70cb02e8e473",
  "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
  "item_id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
  "status": "CHECKED_OUT",
  "reserved_at": "2025-01-01T10:00:00Z",
  "checked_out_at": "2025-01-01T10:00:00Z",
  "due_at": "2025-01-08T10:00:00Z",
  "returned_at": null,
  "fee_charged_paise": 0
}
```

Record a payment:

```http
POST /api/v1/members/8f41ee38-48ad-4b13-95af-4f3735e94971/payments
Content-Type: application/json

{
  "amount_paise": 500,
  "note": "Partial settlement"
}
```

The `201 Created` response uses `PaymentRead`:

```json
{
  "id": "728932e3-7b11-42b7-8fa9-2f90c107b10c",
  "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
  "amount_paise": 500,
  "paid_at": "2025-01-10T10:00:00Z",
  "note": "Partial settlement"
}
```

A member statement (`GET /api/v1/members/{member_id}/statement`) uses
`MemberStatementRead`:

```json
{
  "member": {
    "id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
    "name": "Asha Rao",
    "phone": "+919876543210",
    "joined_at": "2025-01-01T10:00:00Z",
    "status": "ACTIVE",
    "fee_balance_paise": 500
  },
  "loans": [
    {
      "loan": {
        "id": "a9ef973c-b2a7-46aa-90a0-70cb02e8e473",
        "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
        "item_id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
        "status": "RETURNED",
        "reserved_at": "2025-01-01T10:00:00Z",
        "checked_out_at": "2025-01-01T10:00:00Z",
        "due_at": "2025-01-08T10:00:00Z",
        "returned_at": "2025-01-09T10:01:00Z",
        "fee_charged_paise": 1000
      },
      "item": {
        "id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
        "name": "Cordless Drill",
        "category": "Tools",
        "replacement_value_paise": 50000,
        "condition_note": "Good",
        "status": "AVAILABLE"
      },
      "overdue": false
    }
  ],
  "payments": [
    {
      "id": "728932e3-7b11-42b7-8fa9-2f90c107b10c",
      "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
      "amount_paise": 500,
      "paid_at": "2025-01-10T10:00:00Z",
      "note": "Partial settlement"
    }
  ],
  "eligibility_reasons": []
}
```

`GET /api/v1/loans/overdue` returns a JSON array of `LoanRead`:

```json
[
  {
    "id": "a9ef973c-b2a7-46aa-90a0-70cb02e8e473",
    "member_id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
    "item_id": "55a835bb-e7d4-40d0-b729-1d6e8966b0bd",
    "status": "CHECKED_OUT",
    "reserved_at": "2025-01-01T10:00:00Z",
    "checked_out_at": "2025-01-01T10:00:00Z",
    "due_at": "2025-01-08T10:00:00Z",
    "returned_at": null,
    "fee_charged_paise": 0
  }
]
```

Overdue status is derived from `due_at` and is not an additional response
field.

Errors use a stable envelope, for example a reservation conflict:

```json
{
  "error": {
    "code": "item_unavailable",
    "message": "Item is not available for reservation"
  }
}
```

## Identity limitation

There is no authentication or identity service in M2. Reservation, checkout,
and cancellation accept `member_id` in the request body because the existing
rental service methods require it. The API passes that ID to the service, which
checks reservation ownership where applicable. A client-supplied ID is not
proof of identity and must not be used as authorization in a public system.
Authentication and authorization are outside M3.

## Database and transaction lifecycle

`get_session_factory()` provides the configured `SessionLocal` factory, and
`get_services()` constructs request-scoped service objects around that factory.
Services own all SQLAlchemy sessions and transaction boundaries. Successful
service operations commit; exceptions leave the service context to roll back.
This keeps M2 lock ordering, atomicity, and concurrency behavior unchanged.

Bulk reservation expiration remains part of the existing rental-service
behavior. Item listing may expire eligible reservations before returning the
filtered page; the candidate query and per-item lock/recheck rules remain in
the service, not in the router.

No new database tables or migrations were required for M3.

## Test clock

`X-Test-Clock` is optional and accepts an ISO 8601 timestamp with an explicit
timezone. The dependency converts it to aware UTC and creates an immutable
clock object for that request. It does not mutate a global clock, so concurrent
requests cannot affect one another.

The override is enabled only when `ENVIRONMENT` is `development` or `test`.
Sending the header in other environments returns HTTP 403. An absent header
uses `SystemClock`. A malformed or timezone-naive value returns HTTP 422.

Tests also override the session-factory dependency to bind service operations
to rollback-isolated PostgreSQL transactions.

## Configuration and CORS

`DATABASE_URL` is required; application configuration fails if it is absent.
`ENVIRONMENT` defaults to `production`, so the test clock is disabled unless
`development` or `test` is explicitly configured. The local `.env.example`
sets development mode and a placeholder PostgreSQL URL.

`APP_NAME` and `LOG_LEVEL` optionally configure the API title and application
logging level. `DATABASE_URL` configures the SQLAlchemy and Alembic connection.
`POSTGRES_PASSWORD` is not read by the application; it is a placeholder for a
local PostgreSQL server administrator to use if needed.

`CORS_ORIGINS` is a JSON array of explicit HTTP(S) origins, for example
`["http://localhost:5173","http://127.0.0.1:5173"]`. Wildcard origins and
origins containing paths are rejected. CORS credentials are disabled; the
allowed methods are GET, POST, PATCH, and DELETE, and allowed request headers
are Content-Type and X-Test-Clock. An empty origin list disables CORS.

## Error contract

Errors use this envelope:

```json
{
  "error": {
    "code": "item_unavailable",
    "message": "Item is not available for reservation"
  }
}
```

Validation errors return HTTP 422 with sanitized location/message/type details.
Missing domain entities return HTTP 404, reservation ownership failures return
HTTP 403, and business conflicts return HTTP 409. Unexpected exceptions are
logged server-side with method and path and return a generic HTTP 500 response.
Exception details are not returned to clients, and request bodies are not
logged.

Request logs record method, path, response status, and duration. They do not
record names, phone numbers, request bodies, or credentials.

## Validation

Run API and service tests with:

```powershell
uv run pytest backend\tests\api backend\tests\services -q
```

Run all tests and backend quality checks from the project root with:

```powershell
uv run pytest -q
uv run ruff check backend
uv run ruff format --check backend
uv run alembic check
```

Swagger UI is available at `/docs`, OpenAPI at `/openapi.json`, and the local
API base URL is `http://127.0.0.1:8000/api/v1`.

PostgreSQL concurrency tests continue to use the dedicated
`equipment_rental_m2_test` database and independent connections.

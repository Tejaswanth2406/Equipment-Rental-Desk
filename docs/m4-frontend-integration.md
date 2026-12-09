# M4 Frontend Integration Handover

This document describes the M3 API contract used by the Vue frontend. The M4
client integrates these existing routes without changing backend contracts.

## A. Backend connection

- Local API base URL: `http://127.0.0.1:8000/api/v1`
- Local Swagger UI: `http://127.0.0.1:8000/docs`
- Local OpenAPI document: `http://127.0.0.1:8000/openapi.json`
- Health endpoint: `http://127.0.0.1:8000/health`

The backend requires `DATABASE_URL`. Set `ENVIRONMENT=development` for local
development and configure `CORS_ORIGINS` as a JSON list of exact frontend
origins, for example:

```dotenv
ENVIRONMENT=development
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

The backend rejects wildcard and path-bearing origins, disables CORS
credentials, and allows GET, POST, PATCH, DELETE plus the `Content-Type` and
`X-Test-Clock` request headers. Production deployments must configure their
own exact frontend origin. The Vue frontend uses the build-time
`VITE_API_BASE_URL` setting to select the API base URL. This variable is read
by Vite in the frontend and is not read by the backend. The local example
configuration is provided in `frontend/.env.example`.

## B. Endpoints

Every business route is prefixed by `/api/v1`. UUID path and member IDs are
JSON strings. All response bodies use the schemas described below.

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/members` | `MemberCreate` | `MemberRead` (201) |
| GET | `/members?limit=&offset=` | bounded pagination | `MemberRead[]` |
| GET | `/members/{member_id}` | UUID path parameter | `MemberRead` |
| PATCH | `/members/{member_id}` | `MemberUpdate` | `MemberRead` |
| POST | `/members/{member_id}/suspend` | none | `MemberRead` |
| POST | `/members/{member_id}/reactivate` | none | `MemberRead` |
| GET | `/members/{member_id}/statement` | UUID path parameter | `MemberStatementRead` |
| POST | `/members/{member_id}/payments` | `PaymentCreate` | `PaymentRead` (201) |
| POST | `/members/{member_id}/wallet/top-ups` | `WalletTopUpCreate` | `PaymentRead` (201) |
| POST | `/items` | `ItemCreate` | `ItemRead` (201) |
| GET | `/items?search=&category=&available_only=&limit=&offset=` | optional filters and bounded pagination | `ItemRead[]` |
| GET | `/items/{item_id}` | UUID path parameter | `ItemRead` |
| PATCH | `/items/{item_id}` | `ItemUpdate` | `ItemRead` |
| POST | `/items/{item_id}/reserve` | `ReservationRequest` | `LoanRead` (201) |
| POST | `/items/{item_id}/checkout` | `CheckoutRequest` | `LoanRead` |
| POST | `/loans/{loan_id}/return` | UUID path parameter | `LoanRead` |
| POST | `/loans/{loan_id}/cancel` | `CancellationRequest` | `LoanRead` |
| GET | `/loans/overdue` | none | `LoanRead[]` |
| POST | `/items/{item_id}/maintenance` | UUID path parameter | `ItemRead` |
| DELETE | `/items/{item_id}/maintenance` | UUID path parameter | `ItemRead` |

Item search is case-insensitive over names. Category is exact, and
`available_only` is a boolean. List responses are arrays, not metadata
envelopes; the backend currently provides no total count. Member statements
return all loan and payment history without pagination.

### Request fields

- `MemberCreate`: `name`, `phone`. Phone numbers use E.164-style syntax:
  optional leading `+`, then 7–15 digits, no internal separators.
- `MemberUpdate`: one or both of `name`, `phone`; null and unknown fields are
  rejected.
- `ItemCreate`: `name`, `category`, positive integer `replacement_value_paise`,
  optional `condition_note`.
- `ItemUpdate`: one or more editable item fields; status and rental-controlled
  fields are rejected. `condition_note` may be null to clear it.
- Reservation, checkout, and cancellation bodies contain `member_id`.
- `PaymentCreate`: positive integer `amount_paise`, optional `note`.
- `WalletTopUpCreate`: positive integer `amount_paise`, optional `note`. This
  staff workspace operation adds funds to the member's spendable wallet.
- Return and maintenance operations have no request body.

## C. Data conventions

Representative response fields:

```json
{
  "id": "8f41ee38-48ad-4b13-95af-4f3735e94971",
  "name": "Asha Rao",
  "phone": "+919876543210",
  "joined_at": "2025-01-01T10:00:00Z",
  "status": "ACTIVE",
  "fee_balance_paise": 0,
  "wallet_balance_paise": 0
}
```

- IDs are UUIDs serialized as strings.
- Money and fees are integer paise; divide by 100 for rupee display.
- Timestamps are timezone-aware ISO 8601 strings normalized to UTC (`Z`).
  Convert to `Asia/Kolkata` in the UI for local date/time display.
- Item states: `AVAILABLE`, `RESERVED`, `CHECKED_OUT`,
  `UNDER_MAINTENANCE`.
- Loan states: `RESERVED`, `CHECKED_OUT`, `RETURNED`, `CANCELLED`, `EXPIRED`.
- Member states: `ACTIVE`, `SUSPENDED`.
- Outstanding balance above ₹100 blocks new rentals; exactly ₹100 is allowed.
- Fee payments debit both the outstanding balance and wallet; the wallet must
  contain enough funds. Wallet top-ups increase the wallet without changing
  outstanding fees. Both appear in statement history with a transaction type.
- Reservations expire at 48 hours; loans are due seven days after checkout.
- Late fees are ₹10 per overdue IST calendar date, capped at ₹200 and item
  replacement value.
- Maintenance takes precedence over availability. Returning a loan does not
  release an item already under maintenance.

`MemberStatementRead` contains `member`, `loans`, `payments`, and
`eligibility_reasons`. Each `loans` entry contains a `loan`, its `item`, and a
derived `overdue` boolean. There is no separate active-loan array; active loans
are identifiable by `loan.status` (`RESERVED` or `CHECKED_OUT`).

## D. Error handling

Errors use this JSON shape:

```json
{
  "error": {
    "code": "item_unavailable",
    "message": "Item is not available for reservation"
  }
}
```

Common status mapping:

| HTTP status | Meaning |
|---|---|
| 400 | Other domain request error |
| 403 | Reservation ownership failure |
| 404 | Member, item, or loan not found |
| 409 | Eligibility, state, expiry, availability, or payment conflict |
| 422 | Request validation or invalid-time error |
| 500 | Unexpected internal error; response is sanitized |

Display the server-provided `error.message` as user-facing feedback where
appropriate. Use `error.code` for stable behavior; do not parse message text.
For `member_ineligible`, optional `error.details.reasons` lists the blocking
reasons. Never expose raw stack traces or database diagnostics in the UI.

## E. Frontend integration examples

The following examples use the actual API paths and request bodies:

```js
const API_BASE_URL = "http://127.0.0.1:8000/api/v1";

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(body.error?.message ?? "Request failed");
  }
  return body;
}

const items = await apiRequest(
  "/items?search=drill&category=Tools&available_only=true&limit=20&offset=0",
);
const member = await apiRequest("/members/8f41ee38-48ad-4b13-95af-4f3735e94971");

const reservation = await apiRequest(
  "/items/55a835bb-e7d4-40d0-b729-1d6e8966b0bd/reserve",
  {
    method: "POST",
    body: JSON.stringify({
      member_id: "8f41ee38-48ad-4b13-95af-4f3735e94971",
    }),
  },
);

const checkedOutLoan = await apiRequest(
  "/items/55a835bb-e7d4-40d0-b729-1d6e8966b0bd/checkout",
  {
    method: "POST",
    body: JSON.stringify({
      member_id: "8f41ee38-48ad-4b13-95af-4f3735e94971",
    }),
  },
);

const returnedLoan = await apiRequest(
  `/loans/${checkedOutLoan.id}/return`,
  { method: "POST" },
);

const payment = await apiRequest(
  "/members/8f41ee38-48ad-4b13-95af-4f3735e94971/wallet/top-ups",
  {
    method: "POST",
    body: JSON.stringify({ amount_paise: 300000, note: "Staff wallet top-up" }),
  },
);

const feePayment = await apiRequest(
  "/members/8f41ee38-48ad-4b13-95af-4f3735e94971/payments",
  {
    method: "POST",
    body: JSON.stringify({ amount_paise: 500, note: "Partial settlement" }),
  },
);

const statement = await apiRequest(
  "/members/8f41ee38-48ad-4b13-95af-4f3735e94971/statement",
);
```

Load overdue loans with `GET /loans/overdue`. The wallet top-up and fee payment
routes are staff operations in the desk interface; the API currently has no
authentication, so do not expose them to untrusted users. Paginated arrays can be advanced
by increasing `offset`; because no total is returned, stop when a page
contains fewer entries than the requested `limit`.

## F. Limitations

There is no authentication or authorization. Client-supplied member IDs are
identifiers only and are not verified identities. Do not treat them as
credentials or expose administrative operations to untrusted users.

The API has no global request-body size limit. Payment notes and item
condition notes have no explicit length bound. List responses omit total-count
metadata, and member statements are unpaginated; these limitations should be
addressed before using large datasets or production traffic.

The overdue response includes loan IDs but not the related member or item
records. The frontend resolves those records using the existing individual
member and item GET routes, deduplicating IDs and limiting lookup concurrency.
If a lookup fails, the UI displays the corresponding ID instead of implying
that the record does not exist.

# M1 Specification: M2 Business-Rule Test Cases

These deterministic cases specify M2 service behavior. They use a controlled
UTC clock and assert that rejected actions do not leave partial changes, except
where an expired reservation must be committed as history before rejection.
The boundary assumptions are recorded in the README. M2 service tests now cover
these rules without implementing M3 HTTP endpoints.

| Test ID | Scenario | Initial state | Controlled clock/time | Action | Expected result | Expected database changes |
|---|---|---|---|---|---|---|
| M2-STATE-01 | Valid item transitions | Available item; active member | 2025-01-01T10:00Z | Reserve, check out, then return | Each transition succeeds | Loan timestamps/status progress; item ends Available |
| M2-STATE-02 | Invalid item transition | Item already Checked Out | 2025-01-01T10:00Z | Reserve the item again | Clear conflict error | No rows change |
| M2-RES-01 | Reservation at 47h59m | Reserved at 2025-01-01T10:00Z; item Reserved | 2025-01-03T09:59Z | Read item and check it out | Reservation remains valid; checkout succeeds | Loan gets checkout/due timestamps; item becomes Checked Out |
| M2-RES-02 | Reservation at 48h01m | Reserved at 2025-01-01T10:00Z; item Reserved | 2025-01-03T10:01Z | Read item, then attempt checkout | Read treats reservation as expired; checkout is rejected | Loan becomes Expired and item Available during read/write expiry enforcement |
| M2-RES-03 | Exact reservation expiry boundary | Reserved at 2025-01-01T10:00Z; item Reserved | 2025-01-03T10:00:00Z | Attempt checkout | Reservation is expired at exactly 48 hours; checkout is rejected | Loan becomes Expired; item becomes Available; no checkout timestamp is written |
| M2-RES-04 | Checkout waits across expiry boundary | Reserved item; checkout request starts before expiry while another transaction holds the item lock | Advance the controlled clock to exactly 48 hours while checkout is blocked | Release the item lock and let checkout continue | Checkout is rejected using the post-lock time | Loan becomes Expired; item becomes Available; no checkout timestamp is written |
| M2-RES-05 | Bulk expiry skips fresh reservation | Reservation is 47 hours old; another transaction holds the member lock | Fixed check time at 47 hours after reservation | Run bulk expiry while the member remains locked | Bulk expiry completes without waiting and reports no expired reservation | Loan remains Reserved; item remains Reserved |
| M2-DATE-01 | Seven-day loan duration | Reserved item; active member | Check out at 2025-01-01T10:00Z | Check out the loan | Due exactly seven days after checkout | `checked_out_at` and `due_at` are recorded with a seven-day interval |
| M2-FEE-01 | Late calendar-day fee | Checked out; due 2025-01-08T10:00Z | Return 2025-01-09T00:01Z | Return the item | One late calendar day is charged: ₹10 | Loan fee +₹1,000 paise; member balance +₹1,000 paise |
| M2-FEE-02 | ₹200 per-loan cap | Checked out; fee would exceed ₹200 | Return more than 20 late calendar days | Return the item | Fee is capped at ₹200 | Loan fee is at most 20,000 paise |
| M2-FEE-03 | Replacement-value cap | Checked out item with replacement value ₹50 | Return late enough to exceed ₹50 | Return the item | Fee is capped at ₹50 | Loan fee is at most 5,000 paise |
| M2-FEE-04 | IST calendar-date rule, not elapsed-duration ceiling | Due at 2025-01-01T10:00Z | Return at 2025-01-02T10:01Z | Return the item | Consecutive IST dates charge one late calendar day: ₹10, despite 24h01m elapsed | Loan fee +₹1,000 paise; member balance +₹1,000 paise |
| M2-FEE-05 | Return waits across due time and IST midnight | Due at 2025-01-01T18:29Z; item lock held by another transaction | Return begins at due time; advance clock to 2025-01-01T18:31Z while blocked | Release the item lock and return | Post-lock time is used; IST date boundary adds one fee day | Loan returned at 18:31Z; loan fee and member balance increase by 1,000 paise |
| M2-LOAN-01 | Three active loans allowed | Member has two active loans | 2025-01-01T10:00Z | Reserve one more item | Reservation succeeds | Third active loan is created |
| M2-LOAN-02 | Fourth active loan blocked | Member has three Reserved/Checked Out/Overdue loans | 2025-01-01T10:00Z | Reserve another item | Clear limit error | No new loan; item remains Available |
| M2-BAL-01 | Balance exactly ₹100 | Active member balance ₹100; no long-overdue loan | 2025-01-01T10:00Z | Reserve an item | Allowed because only balances over ₹100 block borrowing | Reservation and item state are recorded |
| M2-BAL-02 | Balance over ₹100 | Active member balance ₹100.01 | 2025-01-01T10:00Z | Reserve or check out | Clear unpaid-balance error | No loan/item state changes |
| M2-OVERDUE-01 | More than 14 days overdue | Checked Out loan due 2025-01-01T10:00Z | 2025-01-15T10:00:01Z | Reserve or check out | Member is blocked | No new loan/item state changes |
| M2-MEMBER-01 | Suspended member transaction | Suspended member; Available item | 2025-01-01T10:00Z | Reserve or check out | Clear suspended-member error | No loan/item state changes; history remains intact |
| M2-RETURN-01 | Return without checkout | Reserved or never-checked-out loan | 2025-01-01T10:00Z | Return the loan | Clear invalid-state error | No fee or balance changes |
| M2-RETURN-02 | Double return | Loan already Returned | Later fixed time | Return the same loan again | Clear invalid-state error | Original return/fee/balance remain unchanged |
| M2-PAY-01 | Payment exceeds outstanding balance | Member owes ₹50 | 2025-01-01T10:00Z | Record ₹51 payment | Clear validation error | No payment row or balance change |
| M2-PAY-02 | Payment waits for member lock | Member owes ₹100; payment waits on a separately held member lock | Advance the fixed clock by five minutes while blocked | Release the lock and record ₹40 payment | Payment timestamp equals the post-lock time | Payment row records the advanced time; balance becomes ₹60 |
| M2-MAINT-01 | Maintenance during checkout | Item Checked Out with an active loan | 2025-01-01T10:00Z | Staff requests Under Maintenance | Staff transition succeeds; the open loan remains checked out | Item becomes Under Maintenance; loan history is unchanged; return must not make it Available until staff clears maintenance |
| M2-MAINT-02 | Maintenance during reservation | Item Reserved with an active reservation | 2025-01-01T10:00Z | Staff requests Under Maintenance | Reservation is cancelled and retained in history; item transition succeeds | Loan becomes Cancelled; item becomes Under Maintenance; no checkout timestamp is written |
| M2-CONC-01 | Concurrent checkout attempts | One valid reservation for an item | Two requests at the same fixed instant | Both attempt checkout concurrently | Exactly one succeeds; the other receives a conflict | One checkout transition only; no duplicate active loan |
| M2-CONC-02 | Bulk expiry and maintenance contend on an item/member | Two expired reservations for one member; maintenance holds the later item before locking the member | Fixed time at or after both expiry times | Run bulk expiry while maintenance resumes | Both operations complete without deadlock | Expiry remains atomic per loan/item; maintenance item ends under maintenance |
| M2-CONC-03 | Maintenance races with reservation | Available item; active member; both requests wait on the same held item lock | 2025-01-01T10:00Z | Release both waiting operations | Maintenance succeeds; reservation either fails or is subsequently cancelled | Item ends under maintenance with no active loan |

## Implemented test coverage

The original 21 cases remain the specification baseline. Additional cases for
reservation cancellation, exact 48-hour expiry, fresh-reservation expiry
filtering, late return one minute after the due instant, the exact 14-day
eligibility threshold, payment validation and post-lock timestamps, maintenance
release, transaction rollback, and concurrency are covered by:

- `backend/tests/unit/test_domain_policies.py`
- `backend/tests/services/test_rentals.py`
- `backend/tests/services/test_account_operations.py`
- `backend/tests/services/test_maintenance.py`
- `backend/tests/integration/test_concurrency.py`

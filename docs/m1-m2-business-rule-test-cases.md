# M1 Specification: M2 Business-Rule Test Cases

These are planned deterministic service/API tests for M2. They specify behavior only;
M1 does not implement these operations. Unless a case overrides it, use a fixed
UTC clock and assert that rejected actions leave all rows unchanged.

| Test ID | Scenario | Initial state | Controlled clock/time | Action | Expected result | Expected database changes |
|---|---|---|---|---|---|---|
| M2-STATE-01 | Valid item transitions | Available item; active member | 2025-01-01T10:00Z | Reserve, check out, then return | Each transition succeeds | Loan timestamps/status progress; item ends Available |
| M2-STATE-02 | Invalid item transition | Item already Checked Out | 2025-01-01T10:00Z | Reserve the item again | Clear conflict error | No rows change |
| M2-RES-01 | Reservation at 47h59m | Reserved at 2025-01-01T10:00Z; item Reserved | 2025-01-03T09:59Z | Read item and check it out | Reservation remains valid; checkout succeeds | Loan gets checkout/due timestamps; item becomes Checked Out |
| M2-RES-02 | Reservation at 48h01m | Reserved at 2025-01-01T10:00Z; item Reserved | 2025-01-03T10:01Z | Read item, then attempt checkout | Read treats reservation as expired; checkout is rejected | Loan becomes Expired and item Available during read/write expiry enforcement |
| M2-RES-03 | Exact reservation expiry boundary | Reserved at 2025-01-01T10:00Z; item Reserved | 2025-01-03T10:00:00Z | Attempt checkout | Reservation is expired at exactly 48 hours; checkout is rejected | Loan becomes Expired; item becomes Available; no checkout timestamp is written |
| M2-DATE-01 | Seven-day loan duration | Reserved item; active member | Check out at 2025-01-01T10:00Z | Check out the loan | Due exactly seven days after checkout | `checked_out_at` and `due_at` are recorded with a seven-day interval |
| M2-FEE-01 | Late calendar-day fee | Checked out; due 2025-01-08T10:00Z | Return 2025-01-09T00:01Z | Return the item | One late calendar day is charged: ₹10 | Loan fee +₹1,000 paise; member balance +₹1,000 paise |
| M2-FEE-02 | ₹200 per-loan cap | Checked out; fee would exceed ₹200 | Return more than 20 late calendar days | Return the item | Fee is capped at ₹200 | Loan fee is at most 20,000 paise |
| M2-FEE-03 | Replacement-value cap | Checked out item with replacement value ₹50 | Return late enough to exceed ₹50 | Return the item | Fee is capped at ₹50 | Loan fee is at most 5,000 paise |
| M2-LOAN-01 | Three active loans allowed | Member has two active loans | 2025-01-01T10:00Z | Reserve one more item | Reservation succeeds | Third active loan is created |
| M2-LOAN-02 | Fourth active loan blocked | Member has three Reserved/Checked Out/Overdue loans | 2025-01-01T10:00Z | Reserve another item | Clear limit error | No new loan; item remains Available |
| M2-BAL-01 | Balance exactly ₹100 | Active member balance ₹100; no long-overdue loan | 2025-01-01T10:00Z | Reserve an item | Allowed because only balances over ₹100 block borrowing | Reservation and item state are recorded |
| M2-BAL-02 | Balance over ₹100 | Active member balance ₹100.01 | 2025-01-01T10:00Z | Reserve or check out | Clear unpaid-balance error | No loan/item state changes |
| M2-OVERDUE-01 | More than 14 days overdue | Checked Out loan due 2025-01-01T10:00Z | 2025-01-15T10:00:01Z | Reserve or check out | Member is blocked | No new loan/item state changes |
| M2-MEMBER-01 | Suspended member transaction | Suspended member; Available item | 2025-01-01T10:00Z | Reserve or check out | Clear suspended-member error | No loan/item state changes; history remains intact |
| M2-RETURN-01 | Return without checkout | Reserved or never-checked-out loan | 2025-01-01T10:00Z | Return the loan | Clear invalid-state error | No fee or balance changes |
| M2-RETURN-02 | Double return | Loan already Returned | Later fixed time | Return the same loan again | Clear invalid-state error | Original return/fee/balance remain unchanged |
| M2-PAY-01 | Payment exceeds outstanding balance | Member owes ₹50 | 2025-01-01T10:00Z | Record ₹51 payment | Clear validation error | No payment row or balance change |
| M2-MAINT-01 | Maintenance during checkout | Item Checked Out with an active loan | 2025-01-01T10:00Z | Staff requests Under Maintenance | Staff transition succeeds; the open loan remains checked out | Item becomes Under Maintenance; loan history is unchanged; return must not make it Available until staff clears maintenance |
| M2-MAINT-02 | Maintenance during reservation | Item Reserved with an active reservation | 2025-01-01T10:00Z | Staff requests Under Maintenance | Reservation is cancelled and retained in history; item transition succeeds | Loan becomes Cancelled; item becomes Under Maintenance; no checkout timestamp is written |
| M2-CONC-01 | Concurrent checkout attempts | One valid reservation for an item | Two requests at the same fixed instant | Both attempt checkout concurrently | Exactly one succeeds; the other receives a conflict | One checkout transition only; no duplicate active loan |

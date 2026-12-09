from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone

from app.domain.errors import InvalidMonetaryAmount, InvalidStateTransition, InvalidTime
from app.models import ItemStatus, Loan, LoanStatus, Member, MemberStatus

RESERVATION_TTL = timedelta(hours=48)
MAX_ACTIVE_LOANS = 3
MAX_UNPAID_BALANCE_PAISE = 10_000
MAX_SAFE_PAISE = 9_007_199_254_740_991
OVERDUE_BLOCK_PERIOD = timedelta(days=14)
LATE_FEE_PER_DAY_PAISE = 1_000
MAX_LATE_FEE_PAISE = 20_000
IST = timezone(timedelta(hours=5, minutes=30), "IST")

_ACTIVE_LOAN_STATUSES = {LoanStatus.RESERVED, LoanStatus.CHECKED_OUT}
_ITEM_TRANSITIONS = {
    ItemStatus.AVAILABLE: {ItemStatus.RESERVED, ItemStatus.UNDER_MAINTENANCE},
    ItemStatus.RESERVED: {
        ItemStatus.AVAILABLE,
        ItemStatus.CHECKED_OUT,
        ItemStatus.UNDER_MAINTENANCE,
    },
    ItemStatus.CHECKED_OUT: {ItemStatus.AVAILABLE, ItemStatus.UNDER_MAINTENANCE},
    ItemStatus.UNDER_MAINTENANCE: {ItemStatus.AVAILABLE},
}


def require_aware(value: datetime, *, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidTime(f"{name} must be timezone-aware")
    return value


def to_utc(value: datetime, *, name: str = "timestamp") -> datetime:
    return require_aware(value, name=name).astimezone(UTC)


def reservation_is_expired(reserved_at: datetime, now: datetime) -> bool:
    reserved_utc = to_utc(reserved_at, name="reserved_at")
    now_utc = to_utc(now, name="now")
    return now_utc >= reserved_utc + RESERVATION_TTL


def is_overdue(due_at: datetime, now: datetime) -> bool:
    return to_utc(now, name="now") > to_utc(due_at, name="due_at")


def is_overdue_more_than_block_period(due_at: datetime, now: datetime) -> bool:
    return to_utc(now, name="now") > to_utc(due_at, name="due_at") + OVERDUE_BLOCK_PERIOD


def active_loan_count(loans: Sequence[Loan], now: datetime) -> int:
    count = 0
    for loan in loans:
        if loan.status == LoanStatus.CHECKED_OUT:
            count += 1
        elif loan.status == LoanStatus.RESERVED and not reservation_is_expired(
            loan.reserved_at,
            now,
        ):
            count += 1
    return count


def member_eligibility_reasons(
    member: Member,
    loans: Sequence[Loan],
    now: datetime,
    *,
    adds_active_loan: bool,
) -> tuple[str, ...]:
    reasons: list[str] = []
    if member.status != MemberStatus.ACTIVE:
        reasons.append("member is suspended")
    if member.fee_balance_paise > MAX_UNPAID_BALANCE_PAISE:
        reasons.append("outstanding balance exceeds 10000 paise")
    if any(
        loan.status == LoanStatus.CHECKED_OUT
        and loan.due_at is not None
        and is_overdue_more_than_block_period(loan.due_at, now)
        for loan in loans
    ):
        reasons.append("a loan is overdue by more than 14 days")
    current_active_loans = active_loan_count(loans, now)
    if current_active_loans > MAX_ACTIVE_LOANS or (
        adds_active_loan and current_active_loans >= MAX_ACTIVE_LOANS
    ):
        reasons.append("member has reached the maximum of 3 active loans")
    return tuple(reasons)


def late_fee_paise(
    due_at: datetime,
    returned_at: datetime,
    replacement_value_paise: int,
) -> int:
    if type(replacement_value_paise) is not int or replacement_value_paise <= 0:
        raise InvalidMonetaryAmount("replacement value must be a positive integer number of paise")

    due_utc = to_utc(due_at, name="due_at")
    returned_utc = to_utc(returned_at, name="returned_at")
    if returned_utc <= due_utc:
        return 0

    due_date = due_utc.astimezone(IST).date()
    returned_date = returned_utc.astimezone(IST).date()
    overdue_calendar_days = max(1, (returned_date - due_date).days)
    return min(
        overdue_calendar_days * LATE_FEE_PER_DAY_PAISE,
        MAX_LATE_FEE_PAISE,
        replacement_value_paise,
    )


def require_item_transition(current: ItemStatus, target: ItemStatus) -> None:
    if target not in _ITEM_TRANSITIONS[current]:
        raise InvalidStateTransition(
            f"Cannot transition item from {current.value} to {target.value}"
        )


def is_active_loan_status(status: LoanStatus) -> bool:
    return status in _ACTIVE_LOAN_STATUSES

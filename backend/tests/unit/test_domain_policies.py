from datetime import UTC, datetime, timedelta

import pytest
from app.domain.errors import InvalidMonetaryAmount, InvalidStateTransition, InvalidTime
from app.domain.policies import (
    active_loan_count,
    is_overdue,
    is_overdue_more_than_block_period,
    late_fee_paise,
    member_eligibility_reasons,
    require_item_transition,
    reservation_is_expired,
)
from app.models import ItemStatus, Loan, LoanStatus, Member, MemberStatus

NOW = datetime(2025, 1, 1, 10, 0, tzinfo=UTC)


def make_member(
    *,
    balance: int = 0,
    status: MemberStatus = MemberStatus.ACTIVE,
) -> Member:
    return Member(status=status, fee_balance_paise=balance)


def make_loan(
    *,
    status: LoanStatus = LoanStatus.RESERVED,
    reserved_at: datetime = NOW,
    due_at: datetime | None = None,
) -> Loan:
    return Loan(status=status, reserved_at=reserved_at, due_at=due_at)


@pytest.mark.parametrize(
    ("now", "expired"),
    [
        (NOW + timedelta(hours=47, minutes=59), False),
        (NOW + timedelta(hours=48), True),
        (NOW + timedelta(hours=48, seconds=1), True),
    ],
)
def test_reservation_expiry_boundary(now: datetime, expired: bool) -> None:
    assert reservation_is_expired(NOW, now) is expired


def test_overdue_and_fourteen_day_boundary() -> None:
    due_at = NOW
    exactly_due = due_at
    exactly_fourteen_days = due_at + timedelta(days=14)
    just_over_fourteen_days = exactly_fourteen_days + timedelta(microseconds=1)

    assert not is_overdue(due_at, exactly_due)
    assert is_overdue(due_at, exactly_due + timedelta(microseconds=1))
    assert not is_overdue_more_than_block_period(due_at, exactly_fourteen_days)
    assert is_overdue_more_than_block_period(due_at, just_over_fourteen_days)


def test_active_loan_count_excludes_expired_reservations() -> None:
    loans = [
        make_loan(status=LoanStatus.RESERVED),
        make_loan(
            status=LoanStatus.RESERVED,
            reserved_at=NOW - timedelta(hours=48),
        ),
        make_loan(status=LoanStatus.CHECKED_OUT),
    ]

    assert active_loan_count(loans, NOW) == 2


def test_member_balance_boundary_and_active_loan_limit() -> None:
    three_loans = [make_loan() for _ in range(3)]
    allowed = member_eligibility_reasons(
        make_member(balance=10_000),
        three_loans,
        NOW,
        adds_active_loan=False,
    )
    blocked = member_eligibility_reasons(
        make_member(balance=10_001),
        three_loans,
        NOW,
        adds_active_loan=True,
    )

    assert allowed == ()
    assert "outstanding balance exceeds 10000 paise" in blocked
    assert "member has reached the maximum of 3 active loans" in blocked


def test_member_is_blocked_by_suspension_or_long_overdue_loan() -> None:
    overdue_loan = make_loan(
        status=LoanStatus.CHECKED_OUT,
        due_at=NOW - timedelta(days=14, microseconds=1),
    )
    reasons = member_eligibility_reasons(
        make_member(status=MemberStatus.SUSPENDED),
        [overdue_loan],
        NOW,
        adds_active_loan=False,
    )

    assert "member is suspended" in reasons
    assert "a loan is overdue by more than 14 days" in reasons


@pytest.mark.parametrize(
    ("returned_at", "expected_fee"),
    [
        (NOW, 0),
        (NOW + timedelta(minutes=1), 1_000),
        (NOW + timedelta(days=3), 3_000),
        (NOW + timedelta(days=20), 20_000),
        (NOW + timedelta(days=30), 20_000),
    ],
)
def test_late_fee_uses_calendar_days_and_caps(
    returned_at: datetime,
    expected_fee: int,
) -> None:
    assert late_fee_paise(NOW, returned_at, 100_000) == expected_fee


@pytest.mark.parametrize(
    "returned_at",
    [
        NOW + timedelta(hours=23),
        NOW + timedelta(hours=24),
        NOW + timedelta(hours=24, minutes=1),
    ],
)
def test_late_fee_counts_ist_calendar_dates_not_elapsed_24_hour_periods(
    returned_at: datetime,
) -> None:
    assert late_fee_paise(NOW, returned_at, 100_000) == 1_000


def test_late_fee_respects_replacement_value_cap() -> None:
    assert late_fee_paise(NOW, NOW + timedelta(days=30), 15_000) == 15_000


def test_late_fee_uses_ist_calendar_midnight() -> None:
    due_at = datetime(2025, 1, 1, 18, 29, tzinfo=UTC)
    returned_at = datetime(2025, 1, 1, 18, 31, tzinfo=UTC)

    assert late_fee_paise(due_at, returned_at, 100_000) == 1_000


def test_late_fee_rejects_nonpositive_or_noninteger_replacement_value() -> None:
    for replacement_value in (0, -1, 100.5, True):
        with pytest.raises(InvalidMonetaryAmount):
            late_fee_paise(NOW, NOW + timedelta(days=1), replacement_value)


def test_time_policies_reject_naive_timestamps() -> None:
    naive = datetime(2025, 1, 1)

    with pytest.raises(InvalidTime):
        reservation_is_expired(naive, NOW)

    with pytest.raises(InvalidTime):
        late_fee_paise(NOW, naive, 100_000)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ItemStatus.AVAILABLE, ItemStatus.RESERVED),
        (ItemStatus.RESERVED, ItemStatus.CHECKED_OUT),
        (ItemStatus.CHECKED_OUT, ItemStatus.UNDER_MAINTENANCE),
        (ItemStatus.UNDER_MAINTENANCE, ItemStatus.AVAILABLE),
    ],
)
def test_valid_item_transitions(current: ItemStatus, target: ItemStatus) -> None:
    require_item_transition(current, target)


def test_available_item_cannot_transition_directly_to_checked_out() -> None:
    with pytest.raises(InvalidStateTransition):
        require_item_transition(ItemStatus.AVAILABLE, ItemStatus.CHECKED_OUT)

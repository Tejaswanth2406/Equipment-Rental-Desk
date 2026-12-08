from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.domain.errors import (
    ItemNotFound,
    ItemUnavailable,
    LoanNotReturnable,
    MemberIneligible,
    ReservationExpired,
    ReservationNotOwned,
)
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus
from app.services.rentals import RentalService
from sqlalchemy import select
from sqlalchemy.exc import DataError


def add_member(db_session, *, balance: int = 0, status: MemberStatus = MemberStatus.ACTIVE):
    member = Member(
        id=uuid4(),
        name="Service Test Member",
        phone=f"+1{uuid4().int % 10**10:010d}",
        joined_at=fixed_time(),
        status=status,
        fee_balance_paise=balance,
    )
    db_session.add(member)
    db_session.flush()
    return member


def add_item(db_session, *, status: ItemStatus = ItemStatus.AVAILABLE):
    item = Item(
        id=uuid4(),
        name="Service Test Item",
        category="Tools",
        replacement_value_paise=100_000,
        status=status,
    )
    db_session.add(item)
    db_session.flush()
    return item


def fixed_time() -> datetime:
    return datetime(2025, 1, 1, 10, 0, tzinfo=UTC)


def test_reservation_and_checkout_set_consistent_states(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)

    reservation = service.reserve(member.id, item.id)
    assert reservation.status == LoanStatus.RESERVED
    db_session.expire_all()
    assert db_session.get(Item, item.id).status == ItemStatus.RESERVED

    checked_out = service.checkout(member.id, reservation.id)
    assert checked_out.status == LoanStatus.CHECKED_OUT
    assert checked_out.due_at - checked_out.checked_out_at == timedelta(days=7)
    db_session.expire_all()
    assert db_session.get(Item, item.id).status == ItemStatus.CHECKED_OUT


def test_checkout_by_item_uses_active_reservation_and_existing_checks(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    owner = add_member(db_session)
    other_member = add_member(db_session)
    item = add_item(db_session)
    available_item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)

    with pytest.raises(ItemNotFound):
        service.checkout_item(owner.id, uuid4())
    with pytest.raises(ItemUnavailable):
        service.checkout_item(owner.id, available_item.id)

    reservation = service.reserve(owner.id, item.id)
    with pytest.raises(ReservationNotOwned):
        service.checkout_item(other_member.id, item.id)

    checked_out = service.checkout_item(owner.id, item.id)
    assert checked_out.id == reservation.id
    assert checked_out.status == LoanStatus.CHECKED_OUT
    assert checked_out.due_at - checked_out.checked_out_at == timedelta(days=7)


def test_expired_reservation_is_recorded_and_item_can_be_reserved_again(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    first_member = add_member(db_session)
    second_member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    old_reservation = service.reserve(first_member.id, item.id)

    fixed_clock.set(fixed_clock.value + timedelta(hours=48))
    new_reservation = service.reserve(second_member.id, item.id)

    db_session.expire_all()
    assert db_session.get(Loan, old_reservation.id).status == LoanStatus.EXPIRED
    assert new_reservation.status == LoanStatus.RESERVED
    assert db_session.get(Item, item.id).status == ItemStatus.RESERVED


def test_reservation_cancellation_preserves_history_and_releases_item(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    reservation = service.reserve(member.id, item.id)

    cancelled = service.cancel_reservation(member.id, reservation.id)

    db_session.expire_all()
    assert cancelled.status == LoanStatus.CANCELLED
    assert db_session.get(Loan, reservation.id).status == LoanStatus.CANCELLED
    assert db_session.get(Item, item.id).status == ItemStatus.AVAILABLE


def test_expired_checkout_is_rejected_but_expiration_commits(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    reservation = service.reserve(member.id, item.id)
    fixed_clock.set(fixed_clock.value + timedelta(hours=48))

    with pytest.raises(ReservationExpired):
        service.checkout(member.id, reservation.id)

    db_session.expire_all()
    assert db_session.get(Loan, reservation.id).status == LoanStatus.EXPIRED
    assert db_session.get(Item, item.id).status == ItemStatus.AVAILABLE


def test_checkout_requires_own_reservation_and_return_requires_checkout(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    owner = add_member(db_session)
    other_member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    reservation = service.reserve(owner.id, item.id)

    with pytest.raises(ReservationNotOwned):
        service.checkout(other_member.id, reservation.id)
    with pytest.raises(LoanNotReturnable):
        service.return_loan(reservation.id)

    assert service.checkout(owner.id, reservation.id).status == LoanStatus.CHECKED_OUT


def test_duplicate_reservation_is_rejected_without_state_change(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    first_member = add_member(db_session)
    second_member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    service.reserve(first_member.id, item.id)

    with pytest.raises(ItemUnavailable):
        service.reserve(second_member.id, item.id)

    db_session.expire_all()
    assert db_session.scalar(
        select(Loan.id).where(
            Loan.item_id == item.id,
            Loan.status == LoanStatus.RESERVED,
        )
    )


def test_reservation_rejects_suspended_and_over_limit_members(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    suspended = add_member(db_session, status=MemberStatus.SUSPENDED)
    available_item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)

    with pytest.raises(MemberIneligible):
        service.reserve(suspended.id, available_item.id)

    member = add_member(db_session)
    active_items = [add_item(db_session, status=ItemStatus.RESERVED) for _ in range(3)]
    for active_item in active_items:
        db_session.add(
            Loan(
                id=uuid4(),
                member_id=member.id,
                item_id=active_item.id,
                status=LoanStatus.RESERVED,
                reserved_at=fixed_clock.value,
                fee_charged_paise=0,
            )
        )
    db_session.flush()

    with pytest.raises(MemberIneligible):
        service.reserve(member.id, add_item(db_session).id)


def test_balance_over_100_rupees_and_long_overdue_block_reservation(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    service = RentalService(service_session_factory, fixed_clock)
    exactly_one_hundred = add_member(db_session, balance=10_000)
    assert service.reserve(exactly_one_hundred.id, add_item(db_session).id).status == (
        LoanStatus.RESERVED
    )

    balance_member = add_member(db_session, balance=10_001)
    with pytest.raises(MemberIneligible):
        service.reserve(balance_member.id, add_item(db_session).id)

    overdue_member = add_member(db_session)
    checked_out_item = add_item(db_session, status=ItemStatus.CHECKED_OUT)
    db_session.add(
        Loan(
            id=uuid4(),
            member_id=overdue_member.id,
            item_id=checked_out_item.id,
            status=LoanStatus.CHECKED_OUT,
            reserved_at=fixed_clock.value - timedelta(days=30),
            checked_out_at=fixed_clock.value - timedelta(days=29),
            due_at=fixed_clock.value - timedelta(days=15),
            fee_charged_paise=0,
        )
    )
    db_session.flush()

    with pytest.raises(MemberIneligible):
        service.reserve(overdue_member.id, add_item(db_session).id)


def test_return_updates_fee_balance_and_double_return_is_rejected(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    reservation = service.reserve(member.id, item.id)
    checked_out = service.checkout(member.id, reservation.id)
    fixed_clock.set(checked_out.due_at + timedelta(minutes=1))

    returned = service.return_loan(reservation.id)
    assert returned.status == LoanStatus.RETURNED
    assert returned.fee_charged_paise == 1_000
    db_session.expire_all()
    assert db_session.get(Member, member.id).fee_balance_paise == 1_000
    assert db_session.get(Item, item.id).status == ItemStatus.AVAILABLE

    with pytest.raises(LoanNotReturnable):
        service.return_loan(reservation.id)


def test_failed_return_rolls_back_loan_item_and_balance(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    reservation = service.reserve(member.id, item.id)
    checked_out = service.checkout(member.id, reservation.id)
    member.fee_balance_paise = 9_223_372_036_854_775_807
    db_session.flush()
    fixed_clock.set(checked_out.due_at + timedelta(minutes=1))

    with pytest.raises(DataError):
        service.return_loan(reservation.id)

    db_session.expire_all()
    assert db_session.get(Loan, reservation.id).status == LoanStatus.CHECKED_OUT
    assert db_session.get(Item, item.id).status == ItemStatus.CHECKED_OUT
    assert db_session.get(Member, member.id).fee_balance_paise == 9_223_372_036_854_775_807


def test_item_reads_expire_reservations_and_overdue_status_is_derived(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    service = RentalService(service_session_factory, fixed_clock)
    reservation = service.reserve(member.id, item.id)
    fixed_clock.set(fixed_clock.value + timedelta(hours=48))

    assert service.get_item(item.id).status == ItemStatus.AVAILABLE
    db_session.expire_all()
    assert db_session.get(Loan, reservation.id).status == LoanStatus.EXPIRED

    checked_out_member = add_member(db_session)
    checked_out_item = add_item(db_session, status=ItemStatus.CHECKED_OUT)
    due_at = fixed_clock.value - timedelta(minutes=1)
    overdue_loan = Loan(
        id=uuid4(),
        member_id=checked_out_member.id,
        item_id=checked_out_item.id,
        status=LoanStatus.CHECKED_OUT,
        reserved_at=due_at - timedelta(days=7),
        checked_out_at=due_at - timedelta(days=7),
        due_at=due_at,
        fee_charged_paise=0,
    )
    db_session.add(overdue_loan)
    db_session.flush()
    assert overdue_loan.id in {loan.id for loan in service.overdue_loans()}


def test_expiration_is_idempotent_and_preserves_maintenance_state(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session, status=ItemStatus.UNDER_MAINTENANCE)
    reservation = Loan(
        id=uuid4(),
        member_id=member.id,
        item_id=item.id,
        status=LoanStatus.RESERVED,
        reserved_at=fixed_clock.value - timedelta(hours=48),
        fee_charged_paise=0,
    )
    db_session.add(reservation)
    db_session.flush()
    service = RentalService(service_session_factory, fixed_clock)

    assert service.expire_reservations() == 1
    assert service.expire_reservations() == 0
    db_session.expire_all()
    assert db_session.get(Loan, reservation.id).status == LoanStatus.EXPIRED
    assert db_session.get(Item, item.id).status == ItemStatus.UNDER_MAINTENANCE


def test_invalid_item_state_and_missing_item_are_rejected(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    maintenance_item = add_item(db_session, status=ItemStatus.UNDER_MAINTENANCE)
    service = RentalService(service_session_factory, fixed_clock)

    with pytest.raises(ItemUnavailable):
        service.reserve(member.id, maintenance_item.id)

    with pytest.raises(ItemNotFound):
        service.expire_item_reservation(uuid4())

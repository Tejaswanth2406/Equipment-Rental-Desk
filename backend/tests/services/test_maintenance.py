from datetime import UTC, datetime
from uuid import uuid4

import pytest
from app.domain.errors import InvalidStateTransition
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus
from app.services.maintenance import MaintenanceService
from app.services.rentals import RentalService


def add_member(db_session) -> Member:
    member = Member(
        id=uuid4(),
        name="Maintenance Test Member",
        phone=f"+1{uuid4().int % 10**10:010d}",
        joined_at=datetime(2025, 1, 1, tzinfo=UTC),
        status=MemberStatus.ACTIVE,
        fee_balance_paise=0,
    )
    db_session.add(member)
    db_session.flush()
    return member


def add_item(db_session, status: ItemStatus = ItemStatus.AVAILABLE) -> Item:
    item = Item(
        id=uuid4(),
        name="Maintenance Test Item",
        category="Tools",
        replacement_value_paise=100_000,
        status=status,
    )
    db_session.add(item)
    db_session.flush()
    return item


def test_available_item_can_enter_and_leave_maintenance(
    db_session,
    service_session_factory,
) -> None:
    item = add_item(db_session)
    service = MaintenanceService(service_session_factory)

    assert service.place_under_maintenance(item.id).status == ItemStatus.UNDER_MAINTENANCE
    assert service.place_under_maintenance(item.id).status == ItemStatus.UNDER_MAINTENANCE
    assert service.release_maintenance(item.id).status == ItemStatus.AVAILABLE


def test_maintenance_cancels_reserved_loan_and_preserves_history(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    rentals = RentalService(service_session_factory, fixed_clock)
    reservation = rentals.reserve(member.id, item.id)

    MaintenanceService(service_session_factory, fixed_clock).place_under_maintenance(item.id)

    db_session.expire_all()
    assert db_session.get(Loan, reservation.id).status == LoanStatus.CANCELLED
    assert db_session.get(Item, item.id).status == ItemStatus.UNDER_MAINTENANCE


def test_checked_out_item_stays_under_maintenance_after_return(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    rentals = RentalService(service_session_factory, fixed_clock)
    reservation = rentals.reserve(member.id, item.id)
    rentals.checkout(member.id, reservation.id)
    maintenance = MaintenanceService(service_session_factory, fixed_clock)

    maintenance.place_under_maintenance(item.id)
    db_session.expire_all()
    assert db_session.get(Loan, reservation.id).status == LoanStatus.CHECKED_OUT

    rentals.return_loan(reservation.id)
    db_session.expire_all()
    assert db_session.get(Item, item.id).status == ItemStatus.UNDER_MAINTENANCE
    assert maintenance.release_maintenance(item.id).status == ItemStatus.AVAILABLE


def test_maintenance_release_is_blocked_while_active_loan_remains(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = add_member(db_session)
    item = add_item(db_session)
    rentals = RentalService(service_session_factory, fixed_clock)
    reservation = rentals.reserve(member.id, item.id)
    rentals.checkout(member.id, reservation.id)
    maintenance = MaintenanceService(service_session_factory, fixed_clock)
    maintenance.place_under_maintenance(item.id)

    with pytest.raises(InvalidStateTransition):
        maintenance.release_maintenance(item.id)

    db_session.expire_all()
    assert db_session.get(Item, item.id).status == ItemStatus.UNDER_MAINTENANCE

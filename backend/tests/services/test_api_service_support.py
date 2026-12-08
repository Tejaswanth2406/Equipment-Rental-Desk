from datetime import timedelta
from uuid import uuid4

import pytest
from app.domain.errors import InvalidMonetaryAmount
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus, Payment
from app.services.members import MemberService
from app.services.rentals import RentalService


def test_member_creation_updates_listing_and_statement(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    members = MemberService(service_session_factory, fixed_clock)
    rentals = RentalService(service_session_factory, fixed_clock)
    member = members.create_member(name="Asha Rao", phone="+919876543210")
    second_member = members.create_member(name="Bala Sen", phone="+919876543211")
    item = rentals.create_item(
        name="Cordless Drill",
        category="Tools",
        replacement_value_paise=50_000,
    )
    loan = Loan(
        member_id=member.id,
        item_id=item.id,
        status=LoanStatus.CHECKED_OUT,
        reserved_at=fixed_clock.value - timedelta(days=8),
        checked_out_at=fixed_clock.value - timedelta(days=7),
        due_at=fixed_clock.value - timedelta(minutes=1),
        fee_charged_paise=0,
    )
    returned_item = rentals.create_item(
        name="Pruning Shears",
        category="Garden",
        replacement_value_paise=20_000,
    )
    returned_loan = Loan(
        member_id=member.id,
        item_id=returned_item.id,
        status=LoanStatus.RETURNED,
        reserved_at=fixed_clock.value - timedelta(days=20),
        checked_out_at=fixed_clock.value - timedelta(days=19),
        due_at=fixed_clock.value - timedelta(days=12),
        returned_at=fixed_clock.value - timedelta(days=10),
        fee_charged_paise=800,
    )
    payment = Payment(
        member_id=member.id,
        amount_paise=300,
        paid_at=fixed_clock.value - timedelta(days=9),
        note="partial settlement",
    )
    db_session.add_all([loan, returned_loan, payment])
    db_session.flush()
    with service_session_factory.begin() as session:
        stored_member = session.get(Member, member.id)
        stored_member.fee_balance_paise = 500

    updated = members.update_profile(
        member.id,
        {"name": "Asha R.", "phone": "+919876543212"},
    )

    assert updated.name == "Asha R."
    assert updated.phone == "+919876543212"
    assert updated.status == MemberStatus.ACTIVE
    assert updated.fee_balance_paise == 500
    assert updated.joined_at == fixed_clock.value
    members_page = members.list_members(limit=500)
    member_index = next(index for index, entry in enumerate(members_page) if entry.id == member.id)
    second_member_index = next(
        index for index, entry in enumerate(members_page) if entry.id == second_member.id
    )
    assert members.list_members(limit=1, offset=member_index)[0].id == member.id
    assert members.list_members(limit=1, offset=second_member_index)[0].id == second_member.id

    statement = members.get_statement(member.id)
    assert statement.member.fee_balance_paise == 500
    assert [entry.loan.id for entry in statement.loans] == [loan.id, returned_loan.id]
    assert statement.loans[0].item.name == "Cordless Drill"
    assert statement.loans[0].overdue is True
    assert statement.loans[1].loan.fee_charged_paise == 800
    assert statement.loans[1].overdue is False
    assert [entry.id for entry in statement.payments] == [payment.id]
    assert statement.eligibility_reasons == ()


def test_member_profile_update_cannot_change_controlled_fields(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    members = MemberService(service_session_factory, fixed_clock)
    member = members.create_member(name="Controlled Member", phone="+919876543213")

    with pytest.raises(TypeError, match="Unsupported member profile fields"):
        members.update_profile(
            member.id,
            {"status": MemberStatus.SUSPENDED},  # type: ignore[typeddict-item]
        )

    stored = members.get_member(member.id)
    assert stored.status == MemberStatus.ACTIVE
    assert stored.fee_balance_paise == 0


def test_item_creation_update_filtering_and_pagination(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    rentals = RentalService(service_session_factory, fixed_clock)
    drill = rentals.create_item(
        name="Cordless Drill",
        category="Tools",
        replacement_value_paise=50_000,
        condition_note="Good",
    )
    rentals.create_item(
        name="Garden Rake",
        category="Garden",
        replacement_value_paise=12_000,
    )
    rentals.create_item(
        name="Pagination One",
        category="Misc",
        replacement_value_paise=1_000,
    )
    second_page_item = rentals.create_item(
        name="Pagination Two",
        category="Misc",
        replacement_value_paise=1_000,
    )

    updated = rentals.update_item(
        drill.id,
        {
            "name": "Cordless Drill Set",
            "replacement_value_paise": 60_000,
            "condition_note": None,
        },
    )
    assert updated.name == "Cordless Drill Set"
    assert updated.replacement_value_paise == 60_000
    assert updated.condition_note is None
    assert updated.status == ItemStatus.AVAILABLE

    filtered = rentals.list_items(
        search="drill",
        category="Tools",
        available_only=True,
    )
    assert [item.id for item in filtered] == [drill.id]
    page = rentals.list_items(search="Pagination", limit=1, offset=1)
    assert [item.id for item in page] == [second_page_item.id]

    with pytest.raises(TypeError, match="Unsupported item profile fields"):
        rentals.update_item(drill.id, {"status": ItemStatus.UNDER_MAINTENANCE})  # type: ignore[typeddict-item]
    with pytest.raises(InvalidMonetaryAmount):
        rentals.create_item(
            name="Invalid Value",
            category="Tools",
            replacement_value_paise=10.5,  # type: ignore[arg-type]
        )


def test_filtered_item_listing_still_expires_reservations(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    member = Member(
        id=uuid4(),
        name="Expiry Listing Member",
        phone="+919876543214",
        joined_at=fixed_clock.value,
        status=MemberStatus.ACTIVE,
        fee_balance_paise=0,
    )
    db_session.add(member)
    db_session.flush()
    rentals = RentalService(service_session_factory, fixed_clock)
    item = rentals.create_item(
        name="Reserved Saw",
        category="Tools",
        replacement_value_paise=8_000,
    )
    reservation = rentals.reserve(member.id, item.id)
    fixed_clock.set(fixed_clock.value + timedelta(hours=48))

    results = rentals.list_items(search="Reserved Saw", available_only=True)

    db_session.expire_all()
    assert [listed.id for listed in results] == [item.id]
    assert db_session.get(Loan, reservation.id).status == LoanStatus.EXPIRED
    assert db_session.get(Item, item.id).status == ItemStatus.AVAILABLE

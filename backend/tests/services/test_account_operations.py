from datetime import UTC, datetime
from uuid import uuid4

import pytest
from app.domain.errors import (
    InvalidMonetaryAmount,
    MemberIneligible,
    MemberNotFound,
    PaymentExceedsBalance,
    WalletInsufficientFunds,
)
from app.models import Item, ItemStatus, Member, MemberStatus, Payment, PaymentType
from app.services.members import MemberService
from app.services.payments import PaymentService
from sqlalchemy import func, select


def create_member(db_session, *, balance: int = 0) -> Member:
    member = Member(
        id=uuid4(),
        name="Account Service Member",
        phone=f"+1{uuid4().int % 10**10:010d}",
        joined_at=datetime(2025, 1, 1, tzinfo=UTC),
        status=MemberStatus.ACTIVE,
        fee_balance_paise=balance,
    )
    db_session.add(member)
    db_session.flush()
    return member


def test_suspension_and_reactivation_are_idempotent_and_keep_balance(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session, balance=10_500)
    service = MemberService(service_session_factory)

    assert service.suspend(member.id).status == MemberStatus.SUSPENDED
    assert service.suspend(member.id).status == MemberStatus.SUSPENDED
    assert service.reactivate(member.id).status == MemberStatus.ACTIVE
    assert service.reactivate(member.id).status == MemberStatus.ACTIVE

    db_session.expire_all()
    stored = db_session.get(Member, member.id)
    assert stored.status == MemberStatus.ACTIVE
    assert stored.fee_balance_paise == 10_500


def test_member_lookup_returns_existing_member_and_rejects_unknown_id(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session)
    service = MemberService(service_session_factory)

    assert service.get_member(member.id).id == member.id
    with pytest.raises(MemberNotFound):
        service.get_member(uuid4())


def test_reactivated_member_remains_ineligible_for_balance(
    db_session,
    service_session_factory,
    fixed_clock,
) -> None:
    from app.services.rentals import RentalService

    member = create_member(db_session, balance=250_001)
    item = Item(
        id=uuid4(),
        name="Eligibility Item",
        category="Tools",
        replacement_value_paise=10_000,
        status=ItemStatus.AVAILABLE,
    )
    db_session.add(item)
    db_session.flush()

    MemberService(service_session_factory).suspend(member.id)
    MemberService(service_session_factory).reactivate(member.id)

    with pytest.raises(MemberIneligible):
        RentalService(service_session_factory, fixed_clock).reserve(member.id, item.id)


@pytest.mark.parametrize(
    ("amount", "expected_error"),
    [
        (0, InvalidMonetaryAmount),
        (-1, InvalidMonetaryAmount),
        (101, PaymentExceedsBalance),
    ],
)
def test_invalid_or_excessive_payment_is_rejected(
    db_session,
    service_session_factory,
    amount: int,
    expected_error: type[Exception],
) -> None:
    member = create_member(db_session, balance=100)

    with pytest.raises(expected_error):
        PaymentService(service_session_factory).record_payment(member.id, amount)

    db_session.expire_all()
    assert db_session.get(Member, member.id).fee_balance_paise == 100
    assert (
        db_session.scalar(
            select(func.count()).select_from(Payment).where(Payment.member_id == member.id)
        )
        == 0
    )


def test_full_and_partial_payments_reconcile_with_balance(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session, balance=1_000)
    service = PaymentService(service_session_factory)
    top_up = service.add_wallet_funds(member.id, 1_000, "wallet funding")

    partial = service.record_payment(member.id, 400, "partial")
    full = service.record_payment(member.id, 600, "settlement")

    db_session.expire_all()
    assert partial.amount_paise == 400
    assert full.amount_paise == 600
    assert top_up.transaction_type == PaymentType.WALLET_TOP_UP
    assert partial.transaction_type == PaymentType.FEE_PAYMENT
    assert full.transaction_type == PaymentType.FEE_PAYMENT
    assert db_session.get(Member, member.id).fee_balance_paise == 0
    assert db_session.get(Member, member.id).wallet_balance_paise == 0


def test_wallet_top_up_accepts_more_than_2000_rupees_without_changing_fee_balance(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session, balance=500)

    top_up = PaymentService(service_session_factory).add_wallet_funds(member.id, 300_000)

    db_session.expire_all()
    stored = db_session.get(Member, member.id)
    assert top_up.amount_paise == 300_000
    assert top_up.transaction_type == PaymentType.WALLET_TOP_UP
    assert stored.fee_balance_paise == 500
    assert stored.wallet_balance_paise == 300_000


def test_fee_payment_requires_sufficient_wallet_funds(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session, balance=1_000)

    with pytest.raises(WalletInsufficientFunds):
        PaymentService(service_session_factory).record_payment(member.id, 100)

    db_session.expire_all()
    stored = db_session.get(Member, member.id)
    assert stored.fee_balance_paise == 1_000
    assert stored.wallet_balance_paise == 0


def test_payment_is_rejected_when_member_has_no_balance(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session)

    with pytest.raises(PaymentExceedsBalance):
        PaymentService(service_session_factory).record_payment(member.id, 1)


def test_payment_for_unknown_member_is_rejected(service_session_factory) -> None:
    from app.domain.errors import MemberNotFound

    with pytest.raises(MemberNotFound):
        PaymentService(service_session_factory).record_payment(uuid4(), 1)


def test_wallet_top_up_rejects_nonpositive_or_out_of_range_amount(
    db_session,
    service_session_factory,
) -> None:
    member = create_member(db_session)
    service = PaymentService(service_session_factory)

    for amount in (0, -1, 9_007_199_254_740_992):
        with pytest.raises(InvalidMonetaryAmount):
            service.add_wallet_funds(member.id, amount)

    assert db_session.get(Member, member.id).wallet_balance_paise == 0

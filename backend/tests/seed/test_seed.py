from collections import Counter
from uuid import UUID

import pytest
from app.db import seed
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus, Payment
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

SEED_MODELS = {
    Member: tuple(seed.MEMBER_IDS.values()),
    Item: tuple(seed.ITEM_IDS.values()),
    Loan: tuple(seed.LOAN_IDS.values()),
    Payment: tuple(seed.PAYMENT_IDS.values()),
}


def seed_counts(session) -> dict[str, int]:
    return {
        model.__tablename__: session.scalar(
            select(func.count()).select_from(model).where(model.id.in_(ids))
        )
        for model, ids in SEED_MODELS.items()
    }


def seed_identities(session) -> dict[str, set[UUID]]:
    return {
        model.__tablename__: set(session.scalars(select(model.id).where(model.id.in_(ids))))
        for model, ids in SEED_MODELS.items()
    }


def install_transactional_seed_session(monkeypatch, db_session) -> None:
    factory = sessionmaker(
        bind=db_session.connection(),
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    monkeypatch.setattr(seed, "SessionLocal", factory)


def test_seed_is_idempotent_and_reconciles_data(db_session, monkeypatch) -> None:
    install_transactional_seed_session(monkeypatch, db_session)
    seed.seed_database()
    expected_counts = {"members": 8, "items": 12, "loans": 8, "payments": 3}
    first_counts = seed_counts(db_session)
    first_identities = seed_identities(db_session)
    assert first_counts == expected_counts

    ananya = db_session.get(Member, seed.MEMBER_IDS["ananya"])
    assert ananya is not None
    ananya.name = "Existing record is preserved"
    db_session.flush()

    seed.seed_database()
    assert seed_counts(db_session) == first_counts
    assert seed_identities(db_session) == first_identities
    db_session.refresh(ananya)
    assert ananya.name == "Existing record is preserved"

    members = {
        member.id: member
        for member in db_session.scalars(
            select(Member).where(Member.id.in_(seed.MEMBER_IDS.values()))
        )
    }
    items = {
        item.id: item
        for item in db_session.scalars(select(Item).where(Item.id.in_(seed.ITEM_IDS.values())))
    }
    loans = list(db_session.scalars(select(Loan).where(Loan.id.in_(seed.LOAN_IDS.values()))))
    payments = list(
        db_session.scalars(select(Payment).where(Payment.id.in_(seed.PAYMENT_IDS.values())))
    )

    loan_by_id = {loan.id: loan for loan in loans}
    payment_by_id = {payment.id: payment for payment in payments}
    assert loan_by_id[seed.LOAN_IDS["returned_with_fee"]].fee_charged_paise == 20_000
    assert loan_by_id[seed.LOAN_IDS["ananya_returned"]].fee_charged_paise == 10_000
    assert loan_by_id[seed.LOAN_IDS["meera_returned"]].fee_charged_paise == 10_000
    assert payment_by_id[seed.PAYMENT_IDS["ananya"]].amount_paise == 10_000
    assert payment_by_id[seed.PAYMENT_IDS["meera"]].amount_paise == 5_000
    assert payment_by_id[seed.PAYMENT_IDS["arjun"]].amount_paise == 5_000

    assert all(loan.member_id in members for loan in loans)
    assert all(loan.item_id in items for loan in loans)
    assert all(payment.member_id in members for payment in payments)
    active_loans = [
        loan for loan in loans if loan.status in {LoanStatus.RESERVED, LoanStatus.CHECKED_OUT}
    ]
    assert len(active_loans) == 3
    assert len({loan.item_id for loan in active_loans}) == len(active_loans)

    for loan in loans:
        assert isinstance(loan.fee_charged_paise, int)
        if loan.status == LoanStatus.RETURNED:
            assert loan.checked_out_at is not None
            assert loan.due_at is not None
            assert loan.returned_at is not None
            assert loan.checked_out_at <= loan.due_at <= loan.returned_at
        if loan.status in {LoanStatus.RESERVED, LoanStatus.CHECKED_OUT}:
            expected_status = (
                ItemStatus.RESERVED
                if loan.status == LoanStatus.RESERVED
                else ItemStatus.CHECKED_OUT
            )
            assert items[loan.item_id].status == expected_status

    assert all(isinstance(item.replacement_value_paise, int) for item in items.values())
    loan_fees = Counter()
    for loan in loans:
        loan_fees[loan.member_id] += loan.fee_charged_paise
    payment_amounts = Counter()
    for payment in payments:
        assert isinstance(payment.amount_paise, int)
        payment_amounts[payment.member_id] += payment.amount_paise
    for member in members.values():
        assert isinstance(member.fee_balance_paise, int)
        assert member.fee_balance_paise >= 0
        assert member.fee_balance_paise == loan_fees[member.id] - payment_amounts[member.id]

    assert members[seed.MEMBER_IDS["ananya"]].fee_balance_paise == 0
    assert members[seed.MEMBER_IDS["meera"]].fee_balance_paise == 5_000
    assert members[seed.MEMBER_IDS["arjun"]].fee_balance_paise == 15_000

    latest_return_by_member = {
        member_id: max(
            loan.returned_at
            for loan in loans
            if loan.member_id == member_id and loan.returned_at is not None
        )
        for member_id in {loan.member_id for loan in loans if loan.returned_at is not None}
    }
    for payment in payments:
        if payment.member_id in latest_return_by_member:
            assert payment.paid_at >= latest_return_by_member[payment.member_id]

    assert members[seed.MEMBER_IDS["kavya"]].status == MemberStatus.SUSPENDED
    assert {loan.status for loan in loans} >= {
        LoanStatus.EXPIRED,
        LoanStatus.CANCELLED,
    }


def test_seed_failure_rolls_back_all_inserted_records(db_session, monkeypatch) -> None:
    before_counts = seed_counts(db_session)
    factory = sessionmaker(
        bind=db_session.connection(),
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    class FailingCommitSession:
        def __init__(self) -> None:
            self.session = factory()

        def __enter__(self):
            self.session.__enter__()
            return self

        def __exit__(self, *args):
            return self.session.__exit__(*args)

        def __getattr__(self, name):
            return getattr(self.session, name)

        def commit(self) -> None:
            raise RuntimeError("injected commit failure")

    monkeypatch.setattr(seed, "SessionLocal", FailingCommitSession)
    with pytest.raises(RuntimeError, match="injected commit failure"):
        seed.seed_database()

    db_session.expire_all()
    assert seed_counts(db_session) == before_counts

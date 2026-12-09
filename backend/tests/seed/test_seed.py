from collections import Counter
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from app.db import seed
from app.domain.errors import ItemUnavailable
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus, Payment
from app.services.rentals import RentalService
from sqlalchemy import delete, func, select
from sqlalchemy.orm import sessionmaker

SEED_MODELS = {
    Member: tuple(seed.MEMBER_IDS.values()),
    Item: tuple(seed.ITEM_IDS.values()),
    Loan: tuple(seed.LOAN_IDS.values()),
    Payment: tuple(seed.PAYMENT_IDS.values()),
}

# Member.fee_balance_paise stores the authoritative current balance and supports
# opening balances independent of seeded Loan/Payment history (updated
# incrementally on loan returns and payments).
OPENING_BALANCES_PAISE = {
    seed.MEMBER_IDS["ananya"]: 15_000,
    seed.MEMBER_IDS["rahul"]: 0,
    seed.MEMBER_IDS["meera"]: 0,
    seed.MEMBER_IDS["arjun"]: 0,
    seed.MEMBER_IDS["kavya"]: 0,
    seed.MEMBER_IDS["rohan"]: 20_000,
    seed.MEMBER_IDS["diya"]: 0,
    seed.MEMBER_IDS["vikram"]: 0,
}

EXPECTED_MEMBER_BALANCES_PAISE = {
    "ananya": 15_000,
    "rahul": 0,
    "meera": 5_000,
    "arjun": 15_000,
    "kavya": 0,
    "rohan": 20_000,
    "diya": 0,
    "vikram": 0,
}


def seed_counts(session) -> dict[str, int]:
    return {
        model.__tablename__: session.scalar(
            select(func.count()).select_from(model).where(model.id.in_(ids))
        )
        for model, ids in SEED_MODELS.items()
    }


def total_counts(session) -> dict[str, int]:
    return {
        model.__tablename__: session.scalar(select(func.count()).select_from(model))
        for model in SEED_MODELS
    }


def seed_identities(session) -> dict[str, set[UUID]]:
    return {
        model.__tablename__: set(session.scalars(select(model.id).where(model.id.in_(ids))))
        for model, ids in SEED_MODELS.items()
    }


def clear_database_in_transaction(session) -> None:
    """Clear existing rows inside the rolled-back test transaction.

    The integration fixture runs against the local development database, which
    may already contain seeded or manually mutated rows. Clearing inside the
    test transaction isolates seed tests from leftover state without altering
    persisted database data.
    """
    for model in (Payment, Loan, Item, Member):
        session.execute(delete(model))
    session.flush()


def install_transactional_seed_session(monkeypatch, db_session) -> sessionmaker:
    factory = sessionmaker(
        bind=db_session.connection(),
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    monkeypatch.setattr(seed, "SessionLocal", factory)
    return factory


def test_seed_is_idempotent_and_reconciles_data(db_session, monkeypatch) -> None:
    clear_database_in_transaction(db_session)
    install_transactional_seed_session(monkeypatch, db_session)

    seed.seed_database()
    expected_counts = {"members": 8, "items": 12, "loans": 8, "payments": 3}
    first_counts = seed_counts(db_session)
    first_identities = seed_identities(db_session)
    assert first_counts == expected_counts
    assert total_counts(db_session) == expected_counts

    ananya = db_session.get(Member, seed.MEMBER_IDS["ananya"])
    assert ananya is not None
    ananya.name = "Existing record is preserved"
    db_session.flush()

    seed.seed_database()
    assert seed_counts(db_session) == first_counts
    assert total_counts(db_session) == expected_counts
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

    assert items[seed.ITEM_IDS["drill"]].status == ItemStatus.RESERVED
    assert items[seed.ITEM_IDS["ladder"]].status == ItemStatus.CHECKED_OUT
    assert items[seed.ITEM_IDS["projector"]].status == ItemStatus.CHECKED_OUT
    assert items[seed.ITEM_IDS["camera"]].status == ItemStatus.UNDER_MAINTENANCE
    assert seed.ITEM_IDS["camera"] not in {loan.item_id for loan in active_loans}

    for loan in loans:
        assert type(loan.fee_charged_paise) is int
        if loan.status == LoanStatus.RETURNED:
            assert loan.checked_out_at is not None
            assert loan.due_at is not None
            assert loan.returned_at is not None
            assert loan.reserved_at <= loan.checked_out_at <= loan.due_at <= loan.returned_at
        if loan.status in {LoanStatus.RESERVED, LoanStatus.CHECKED_OUT}:
            expected_status = (
                ItemStatus.RESERVED
                if loan.status == LoanStatus.RESERVED
                else ItemStatus.CHECKED_OUT
            )
            assert items[loan.item_id].status == expected_status

    assert all(type(item.replacement_value_paise) is int for item in items.values())
    loan_fees = Counter()
    for loan in loans:
        loan_fees[loan.member_id] += loan.fee_charged_paise
    payment_amounts = Counter()
    for payment in payments:
        assert type(payment.amount_paise) is int
        payment_amounts[payment.member_id] += payment.amount_paise
    for member in members.values():
        assert type(member.fee_balance_paise) is int
        assert member.fee_balance_paise >= 0
        expected_balance = (
            OPENING_BALANCES_PAISE[member.id] + loan_fees[member.id] - payment_amounts[member.id]
        )
        assert member.fee_balance_paise == expected_balance

    for key, expected_balance in EXPECTED_MEMBER_BALANCES_PAISE.items():
        assert members[seed.MEMBER_IDS[key]].fee_balance_paise == expected_balance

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


def test_seed_preserves_existing_records_and_maintenance_remains_unrentable(
    db_session,
    monkeypatch,
) -> None:
    clear_database_in_transaction(db_session)
    factory = install_transactional_seed_session(monkeypatch, db_session)

    custom_member = Member(
        id=uuid4(),
        name="Existing User Member",
        phone="+919900000001",
        joined_at=datetime(2025, 1, 1, tzinfo=UTC),
        status=MemberStatus.ACTIVE,
        fee_balance_paise=0,
    )
    custom_item = Item(
        id=uuid4(),
        name="Existing User Item",
        category="Tools",
        replacement_value_paise=10_000,
        status=ItemStatus.AVAILABLE,
    )
    db_session.add_all([custom_member, custom_item])
    db_session.flush()

    seed.seed_database()

    # Simulate staff placing a checked-out seeded item under maintenance and
    # updating a seeded member's balance; re-seeding must not overwrite either.
    ladder = db_session.get(Item, seed.ITEM_IDS["ladder"])
    rohan = db_session.get(Member, seed.MEMBER_IDS["rohan"])
    assert ladder is not None
    assert rohan is not None
    ladder.status = ItemStatus.UNDER_MAINTENANCE
    rohan.fee_balance_paise = 5_000
    db_session.flush()

    seed.seed_database()
    db_session.expire_all()

    assert db_session.get(Member, custom_member.id).name == "Existing User Member"
    assert db_session.get(Item, custom_item.id).name == "Existing User Item"
    assert db_session.get(Item, seed.ITEM_IDS["ladder"]).status == ItemStatus.UNDER_MAINTENANCE
    assert db_session.get(Member, seed.MEMBER_IDS["rohan"]).fee_balance_paise == 5_000
    assert db_session.get(Item, seed.ITEM_IDS["camera"]).status == ItemStatus.UNDER_MAINTENANCE

    rentals = RentalService(factory)
    with pytest.raises(ItemUnavailable):
        rentals.reserve(custom_member.id, seed.ITEM_IDS["camera"])


def test_seed_failure_rolls_back_all_inserted_records(db_session, monkeypatch) -> None:
    clear_database_in_transaction(db_session)
    before_counts = seed_counts(db_session)
    assert before_counts == {"members": 0, "items": 0, "loans": 0, "payments": 0}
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

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.models import Item, ItemStatus, Loan, LoanStatus, Member, MemberStatus, Payment
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

NOW = datetime(2025, 1, 1, tzinfo=UTC)


def make_member(*, balance: int = 0) -> Member:
    return Member(
        id=uuid4(),
        name="Test Member",
        phone=f"+1{uuid4().int % 10**10:010d}",
        joined_at=NOW,
        status=MemberStatus.ACTIVE,
        fee_balance_paise=balance,
    )


def make_item(*, replacement_value: int = 100_000) -> Item:
    return Item(
        id=uuid4(),
        name="Test Item",
        category="Tools",
        replacement_value_paise=replacement_value,
        status=ItemStatus.AVAILABLE,
    )


def make_loan(
    member_id,
    item_id,
    *,
    status: LoanStatus = LoanStatus.RESERVED,
    reserved_at: datetime = NOW,
    checked_out_at: datetime | None = None,
    due_at: datetime | None = None,
    returned_at: datetime | None = None,
    fee: int = 0,
) -> Loan:
    return Loan(
        id=uuid4(),
        member_id=member_id,
        item_id=item_id,
        status=status,
        reserved_at=reserved_at,
        checked_out_at=checked_out_at,
        due_at=due_at,
        returned_at=returned_at,
        fee_charged_paise=fee,
    )


def assert_rejected(db_session, record) -> None:
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(record)
            db_session.flush()


@pytest.mark.parametrize("balance", [-1])
def test_negative_member_balance_is_rejected(db_session, balance: int) -> None:
    assert_rejected(db_session, make_member(balance=balance))


@pytest.mark.parametrize("replacement_value", [0, -1])
def test_nonpositive_replacement_value_is_rejected(
    db_session,
    replacement_value: int,
) -> None:
    assert_rejected(db_session, make_item(replacement_value=replacement_value))


@pytest.mark.parametrize("amount", [0, -1])
def test_nonpositive_payment_amount_is_rejected(db_session, amount: int) -> None:
    member = make_member()
    db_session.add(member)
    db_session.flush()
    assert_rejected(
        db_session,
        Payment(
            id=uuid4(),
            member_id=member.id,
            amount_paise=amount,
            paid_at=NOW,
        ),
    )


def test_negative_loan_fee_is_rejected(db_session) -> None:
    member = make_member()
    item = make_item()
    db_session.add_all([member, item])
    db_session.flush()
    assert_rejected(db_session, make_loan(member.id, item.id, fee=-1))


@pytest.mark.parametrize(
    ("status", "reserved_at", "checked_out_at", "due_at", "returned_at"),
    [
        (
            LoanStatus.CHECKED_OUT,
            NOW,
            NOW - timedelta(seconds=1),
            NOW + timedelta(days=7),
            None,
        ),
        (
            LoanStatus.CHECKED_OUT,
            NOW,
            NOW + timedelta(days=1),
            NOW,
            None,
        ),
        (
            LoanStatus.RETURNED,
            NOW,
            NOW + timedelta(days=1),
            NOW + timedelta(days=8),
            NOW,
        ),
        (
            LoanStatus.RESERVED,
            NOW,
            NOW + timedelta(seconds=1),
            None,
            None,
        ),
    ],
)
def test_invalid_loan_timestamp_combinations_are_rejected(
    db_session,
    status,
    reserved_at,
    checked_out_at,
    due_at,
    returned_at,
) -> None:
    member = make_member()
    item = make_item()
    db_session.add_all([member, item])
    db_session.flush()
    assert_rejected(
        db_session,
        make_loan(
            member.id,
            item.id,
            status=status,
            reserved_at=reserved_at,
            checked_out_at=checked_out_at,
            due_at=due_at,
            returned_at=returned_at,
        ),
    )


def test_unsupported_status_values_are_rejected(db_session) -> None:
    member = make_member()
    item = make_item()
    db_session.add_all([member, item])
    db_session.flush()

    loan = make_loan(member.id, item.id)
    db_session.add(loan)
    db_session.flush()

    for table, record_id in (
        ("members", member.id),
        ("items", item.id),
        ("loans", loan.id),
    ):
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.execute(
                    text(f"UPDATE {table} SET status = :status WHERE id = :id"),
                    {"status": "UNSUPPORTED", "id": record_id},
                )


@pytest.mark.parametrize("missing_reference", ["member", "item", "payment_member"])
def test_invalid_foreign_keys_are_rejected(db_session, missing_reference: str) -> None:
    member = make_member()
    item = make_item()
    db_session.add_all([member, item])
    db_session.flush()
    missing_id = uuid4()

    if missing_reference == "member":
        record = make_loan(missing_id, item.id)
    elif missing_reference == "item":
        record = make_loan(member.id, missing_id)
    else:
        record = Payment(
            id=uuid4(),
            member_id=missing_id,
            amount_paise=1,
            paid_at=NOW,
        )
    assert_rejected(db_session, record)


def test_duplicate_active_loans_for_an_item_are_rejected(db_session) -> None:
    member = make_member()
    item = make_item()
    db_session.add_all([member, item])
    db_session.flush()
    db_session.add(make_loan(member.id, item.id))
    db_session.flush()

    duplicate = make_loan(member.id, item.id)
    assert_rejected(db_session, duplicate)

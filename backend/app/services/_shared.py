import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.domain.clock import Clock
from app.domain.errors import (
    ConcurrentOperation,
    ItemNotFound,
    LoanNotFound,
    MemberIneligible,
    MemberNotFound,
    MemberSuspended,
)
from app.domain.policies import member_eligibility_reasons, to_utc
from app.models import Item, Loan, LoanStatus, Member, MemberStatus

type SessionFactory = sessionmaker[Session]
logger = logging.getLogger(__name__)


def current_time(clock: Clock) -> datetime:
    return to_utc(clock.now_utc(), name="clock")


def lock_member(session: Session, member_id: UUID) -> Member:
    member = session.scalar(select(Member).where(Member.id == member_id).with_for_update())
    if member is None:
        raise MemberNotFound("Member does not exist")
    return member


def lock_item(session: Session, item_id: UUID) -> Item:
    item = session.scalar(select(Item).where(Item.id == item_id).with_for_update())
    if item is None:
        raise ItemNotFound("Item does not exist")
    return item


def lock_loan(session: Session, loan_id: UUID) -> Loan:
    loan = session.scalar(select(Loan).where(Loan.id == loan_id).with_for_update())
    if loan is None:
        raise LoanNotFound("Loan does not exist")
    return loan


def active_loans_for_member(session: Session, member_id: UUID) -> list[Loan]:
    return list(
        session.scalars(
            select(Loan).where(
                Loan.member_id == member_id,
                Loan.status.in_((LoanStatus.RESERVED, LoanStatus.CHECKED_OUT)),
            )
        )
    )


def require_member_eligibility(
    session: Session,
    member: Member,
    now: datetime,
    *,
    adds_active_loan: bool,
) -> None:
    loans = active_loans_for_member(session, member.id)
    if member.status != MemberStatus.ACTIVE:
        logger.warning(
            "Rental operation rejected",
            extra={
                "operation": "member_eligibility",
                "member_id": str(member.id),
                "reason": "suspended",
            },
        )
        raise MemberSuspended()

    reasons = member_eligibility_reasons(
        member,
        loans,
        now,
        adds_active_loan=adds_active_loan,
    )
    if reasons:
        logger.warning(
            "Rental operation rejected",
            extra={
                "operation": "member_eligibility",
                "member_id": str(member.id),
                "reasons": reasons,
            },
        )
        raise MemberIneligible(reasons)


def active_item_conflict(error: IntegrityError) -> ConcurrentOperation | None:
    diagnostic = getattr(error.orig, "diag", None)
    if getattr(diagnostic, "constraint_name", None) == "uq_loans_active_item":
        return ConcurrentOperation("Item already has an active reservation or checkout")
    return None


def raise_active_item_conflict(error: IntegrityError) -> None:
    conflict = active_item_conflict(error)
    if conflict is not None:
        raise conflict from None
    raise error

import logging
from dataclasses import dataclass
from typing import TypedDict
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.domain.clock import Clock, SystemClock
from app.domain.errors import MemberNotFound
from app.domain.policies import is_overdue, member_eligibility_reasons
from app.models import Item, Loan, LoanStatus, Member, MemberStatus, Payment
from app.services._shared import SessionFactory, current_time, lock_member

logger = logging.getLogger(__name__)


class MemberProfileChanges(TypedDict, total=False):
    name: str
    phone: str


@dataclass(frozen=True)
class LoanStatementEntry:
    loan: Loan
    item: Item
    overdue: bool


@dataclass(frozen=True)
class MemberStatement:
    member: Member
    loans: tuple[LoanStatementEntry, ...]
    payments: tuple[Payment, ...]
    eligibility_reasons: tuple[str, ...]


class MemberService:
    def __init__(
        self,
        session_factory: SessionFactory = SessionLocal,
        clock: Clock | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock or SystemClock()

    def create_member(self, *, name: str, phone: str) -> Member:
        member = Member(
            name=name,
            phone=phone,
            joined_at=current_time(self._clock),
            status=MemberStatus.ACTIVE,
            fee_balance_paise=0,
        )
        with self._session_factory.begin() as session:
            session.add(member)
            session.flush()
        logger.info("Member created", extra={"member_id": str(member.id)})
        return member

    def list_members(self, *, limit: int = 100, offset: int = 0) -> list[Member]:
        with self._session_factory.begin() as session:
            members = session.scalars(
                select(Member).order_by(Member.name, Member.id).limit(limit).offset(offset)
            )
            return list(members)

    def suspend(self, member_id: UUID) -> Member:
        with self._session_factory.begin() as session:
            member = lock_member(session, member_id)
            member.status = MemberStatus.SUSPENDED
            session.flush()
        logger.info("Member suspended", extra={"member_id": str(member_id)})
        return member

    def reactivate(self, member_id: UUID) -> Member:
        with self._session_factory.begin() as session:
            member = lock_member(session, member_id)
            member.status = MemberStatus.ACTIVE
            session.flush()
        logger.info("Member reactivated", extra={"member_id": str(member_id)})
        return member

    def update_profile(
        self,
        member_id: UUID,
        changes: MemberProfileChanges,
    ) -> Member:
        unexpected = changes.keys() - {"name", "phone"}
        if unexpected:
            raise TypeError(f"Unsupported member profile fields: {sorted(unexpected)}")
        with self._session_factory.begin() as session:
            member = lock_member(session, member_id)
            for field, value in changes.items():
                setattr(member, field, value)
            session.flush()
        logger.info("Member profile updated", extra={"member_id": str(member_id)})
        return member

    def get_member(self, member_id: UUID) -> Member:
        with self._session_factory.begin() as session:
            member = session.scalar(select(Member).where(Member.id == member_id))
            if member is None:
                raise MemberNotFound("Member does not exist")
            return member

    def get_statement(self, member_id: UUID) -> MemberStatement:
        instant = current_time(self._clock)
        with self._session_factory.begin() as session:
            member = session.scalar(select(Member).where(Member.id == member_id))
            if member is None:
                raise MemberNotFound("Member does not exist")

            loan_rows = session.execute(
                select(Loan, Item)
                .join(Item, Item.id == Loan.item_id)
                .where(Loan.member_id == member_id)
                .order_by(Loan.reserved_at.desc(), Loan.id)
            ).all()
            loans = tuple(
                LoanStatementEntry(
                    loan=loan,
                    item=item,
                    overdue=(
                        loan.status == LoanStatus.CHECKED_OUT
                        and loan.due_at is not None
                        and is_overdue(loan.due_at, instant)
                    ),
                )
                for loan, item in loan_rows
            )
            payments = tuple(
                session.scalars(
                    select(Payment)
                    .where(Payment.member_id == member_id)
                    .order_by(Payment.paid_at.desc(), Payment.id)
                )
            )
            reasons = member_eligibility_reasons(
                member,
                [entry.loan for entry in loans],
                instant,
                adds_active_loan=True,
            )
            return MemberStatement(
                member=member,
                loans=loans,
                payments=payments,
                eligibility_reasons=reasons,
            )

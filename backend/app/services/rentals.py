import logging
from datetime import datetime, timedelta
from typing import TypedDict
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.domain.clock import Clock, SystemClock
from app.domain.errors import (
    InvalidMonetaryAmount,
    InvalidStateTransition,
    ItemNotFound,
    ItemUnavailable,
    LoanNotFound,
    LoanNotReturnable,
    ReservationExpired,
    ReservationNotOwned,
)
from app.domain.policies import (
    late_fee_paise,
    require_item_transition,
    reservation_is_expired,
    to_utc,
)
from app.models import Item, ItemStatus, Loan, LoanStatus
from app.services._shared import (
    SessionFactory,
    current_time,
    lock_item,
    lock_loan,
    lock_member,
    raise_active_item_conflict,
    require_member_eligibility,
)

logger = logging.getLogger(__name__)


class ItemProfileChanges(TypedDict, total=False):
    name: str
    category: str
    replacement_value_paise: int
    condition_note: str | None


class RentalService:
    def __init__(
        self,
        session_factory: SessionFactory = SessionLocal,
        clock: Clock | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock or SystemClock()

    def expire_item_reservation(
        self,
        item_id: UUID,
        *,
        now: datetime | None = None,
    ) -> bool:
        requested_instant = None if now is None else to_utc(now, name="now")
        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            expired = self._expire_reservation_in_session(
                session,
                item,
                requested_instant,
            )
        if expired:
            logger.info("Reservation expired", extra={"item_id": str(item_id)})
        return expired

    def expire_reservations(self, *, now: datetime | None = None) -> int:
        requested_instant = None if now is None else to_utc(now, name="now")
        reference_time = (
            current_time(self._clock) if requested_instant is None else requested_instant
        )
        cutoff = reference_time - timedelta(hours=48)
        expired_count = 0
        with self._session_factory() as session:
            item_ids = list(
                session.scalars(
                    select(Loan.item_id)
                    .where(
                        Loan.status == LoanStatus.RESERVED,
                        Loan.reserved_at <= cutoff,
                    )
                    .distinct()
                    .order_by(Loan.item_id)
                )
            )
        for item_id in item_ids:
            if self.expire_item_reservation(item_id, now=requested_instant):
                expired_count += 1
        return expired_count

    def get_item(self, item_id: UUID) -> Item:
        self.expire_item_reservation(item_id)
        with self._session_factory.begin() as session:
            return lock_item(session, item_id)

    def create_item(
        self,
        *,
        name: str,
        category: str,
        replacement_value_paise: int,
        condition_note: str | None = None,
    ) -> Item:
        if type(replacement_value_paise) is not int or replacement_value_paise <= 0:
            raise InvalidMonetaryAmount(
                "replacement value must be a positive integer number of paise"
            )
        item = Item(
            name=name,
            category=category,
            replacement_value_paise=replacement_value_paise,
            condition_note=condition_note,
            status=ItemStatus.AVAILABLE,
        )
        with self._session_factory.begin() as session:
            session.add(item)
            session.flush()
        logger.info("Item created", extra={"item_id": str(item.id)})
        return item

    def update_item(self, item_id: UUID, changes: ItemProfileChanges) -> Item:
        unexpected = changes.keys() - {
            "name",
            "category",
            "replacement_value_paise",
            "condition_note",
        }
        if unexpected:
            raise TypeError(f"Unsupported item profile fields: {sorted(unexpected)}")
        if "replacement_value_paise" in changes:
            replacement_value_paise = changes["replacement_value_paise"]
            if type(replacement_value_paise) is not int or replacement_value_paise <= 0:
                raise InvalidMonetaryAmount(
                    "replacement value must be a positive integer number of paise"
                )
        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            for field, value in changes.items():
                setattr(item, field, value)
            session.flush()
        logger.info("Item profile updated", extra={"item_id": str(item_id)})
        return item

    def list_items(
        self,
        *,
        search: str | None = None,
        category: str | None = None,
        available_only: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Item]:
        self.expire_reservations()
        with self._session_factory.begin() as session:
            statement = select(Item)
            if search:
                statement = statement.where(Item.name.icontains(search, autoescape=True))
            if category:
                statement = statement.where(func.lower(Item.category) == category.lower())
            if available_only:
                statement = statement.where(Item.status == ItemStatus.AVAILABLE)
            statement = statement.order_by(Item.name, Item.id).limit(limit).offset(offset)
            return list(session.scalars(statement))

    def reserve(self, member_id: UUID, item_id: UUID) -> Loan:
        self.expire_item_reservation(item_id)
        try:
            with self._session_factory.begin() as session:
                item = lock_item(session, item_id)
                if item.status != ItemStatus.AVAILABLE:
                    logger.warning(
                        "Rental operation rejected",
                        extra={
                            "operation": "reserve",
                            "item_id": str(item_id),
                            "reason": "item unavailable",
                        },
                    )
                    raise ItemUnavailable("Item is not available for reservation")

                member = lock_member(session, member_id)
                instant = current_time(self._clock)
                require_member_eligibility(
                    session,
                    member,
                    instant,
                    adds_active_loan=True,
                )
                require_item_transition(item.status, ItemStatus.RESERVED)

                loan = Loan(
                    member_id=member.id,
                    item_id=item.id,
                    status=LoanStatus.RESERVED,
                    reserved_at=instant,
                    fee_charged_paise=0,
                )
                session.add(loan)
                item.status = ItemStatus.RESERVED
                session.flush()
        except IntegrityError as error:
            raise_active_item_conflict(error)
        logger.info(
            "Reservation created",
            extra={
                "loan_id": str(loan.id),
                "member_id": str(member_id),
                "item_id": str(item_id),
            },
        )
        return loan

    def cancel_reservation(self, member_id: UUID, loan_id: UUID) -> Loan:
        self._expire_loan_reservation(loan_id)
        item_id, owner_id = self._loan_references(loan_id)

        expired_reservation = False
        is_owner = False
        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            lock_member(session, owner_id)
            loan = lock_loan(session, loan_id)
            instant = current_time(self._clock)
            is_owner = loan.member_id == member_id
            expired_reservation = self._expire_locked_reservation(item, loan, instant)
            if not expired_reservation:
                if not is_owner:
                    raise ReservationNotOwned("Reservation belongs to another member")
                if loan.status != LoanStatus.RESERVED:
                    raise InvalidStateTransition("Only a reserved loan can be cancelled")

                if item.status == ItemStatus.RESERVED:
                    require_item_transition(item.status, ItemStatus.AVAILABLE)
                    item.status = ItemStatus.AVAILABLE
                elif item.status != ItemStatus.UNDER_MAINTENANCE:
                    raise InvalidStateTransition("Reserved loan and item state are inconsistent")
                loan.status = LoanStatus.CANCELLED
                session.flush()
        if expired_reservation:
            if not is_owner:
                raise ReservationNotOwned("Reservation belongs to another member")
            raise ReservationExpired("Reservation has expired")
        logger.info(
            "Reservation cancelled",
            extra={"loan_id": str(loan_id), "item_id": str(item_id)},
        )
        return loan

    def checkout(self, member_id: UUID, loan_id: UUID) -> Loan:
        self._expire_loan_reservation(loan_id)
        item_id, owner_id = self._loan_references(loan_id)

        expired_reservation = False
        is_owner = False
        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            member = lock_member(session, owner_id)
            loan = lock_loan(session, loan_id)
            instant = current_time(self._clock)
            is_owner = loan.member_id == member_id

            expired_reservation = self._expire_locked_reservation(item, loan, instant)
            if expired_reservation and loan.status == LoanStatus.EXPIRED:
                session.flush()

            if not expired_reservation:
                if not is_owner:
                    logger.warning(
                        "Rental operation rejected",
                        extra={
                            "operation": "checkout",
                            "loan_id": str(loan_id),
                            "reason": "reservation belongs to another member",
                        },
                    )
                    raise ReservationNotOwned("Reservation belongs to another member")
                if loan.status != LoanStatus.RESERVED:
                    raise InvalidStateTransition("Only a reserved loan can be checked out")
                if item.status != ItemStatus.RESERVED:
                    logger.warning(
                        "Rental operation rejected",
                        extra={
                            "operation": "checkout",
                            "loan_id": str(loan_id),
                            "reason": "item unavailable",
                        },
                    )
                    raise ItemUnavailable("Item is not in the reserved state")

                require_member_eligibility(
                    session,
                    member,
                    instant,
                    adds_active_loan=False,
                )
                require_item_transition(item.status, ItemStatus.CHECKED_OUT)

                loan.status = LoanStatus.CHECKED_OUT
                loan.checked_out_at = instant
                loan.due_at = instant + timedelta(days=7)
                item.status = ItemStatus.CHECKED_OUT
                session.flush()
        if expired_reservation:
            logger.warning(
                "Rental operation rejected",
                extra={
                    "operation": "checkout",
                    "loan_id": str(loan_id),
                    "reason": "reservation expired",
                },
            )
            if not is_owner:
                raise ReservationNotOwned("Reservation belongs to another member")
            raise ReservationExpired("Reservation has expired")
        logger.info(
            "Checkout completed",
            extra={
                "loan_id": str(loan_id),
                "member_id": str(member_id),
                "item_id": str(item_id),
            },
        )
        return loan

    def checkout_item(self, member_id: UUID, item_id: UUID) -> Loan:
        with self._session_factory() as session:
            item_exists = session.scalar(select(Item.id).where(Item.id == item_id))
            if item_exists is None:
                raise ItemNotFound("Item does not exist")
            loan_id = session.scalar(
                select(Loan.id).where(
                    Loan.item_id == item_id,
                    Loan.status == LoanStatus.RESERVED,
                )
            )
        if loan_id is None:
            raise ItemUnavailable("Item does not have an active reservation")
        return self.checkout(member_id, loan_id)

    def return_loan(self, loan_id: UUID) -> Loan:
        item_id, owner_id = self._loan_references(loan_id)

        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            member = lock_member(session, owner_id)
            loan = lock_loan(session, loan_id)
            instant = current_time(self._clock)
            if loan.status != LoanStatus.CHECKED_OUT or loan.due_at is None:
                logger.warning(
                    "Rental operation rejected",
                    extra={
                        "operation": "return",
                        "loan_id": str(loan_id),
                        "reason": "loan is not checked out",
                    },
                )
                raise LoanNotReturnable("Only a checked-out loan can be returned")
            if item.status not in {ItemStatus.CHECKED_OUT, ItemStatus.UNDER_MAINTENANCE}:
                raise InvalidStateTransition("Checked-out loan and item state are inconsistent")

            fee = late_fee_paise(
                loan.due_at,
                instant,
                item.replacement_value_paise,
            )
            loan.status = LoanStatus.RETURNED
            loan.returned_at = instant
            loan.fee_charged_paise = fee
            member.fee_balance_paise += fee
            if item.status == ItemStatus.CHECKED_OUT:
                require_item_transition(item.status, ItemStatus.AVAILABLE)
                item.status = ItemStatus.AVAILABLE
            session.flush()
        logger.info(
            "Return completed",
            extra={
                "loan_id": str(loan_id),
                "member_id": str(owner_id),
                "item_id": str(item_id),
                "fee_charged_paise": fee,
            },
        )
        return loan

    def overdue_loans(self) -> list[Loan]:
        instant = current_time(self._clock)
        with self._session_factory.begin() as session:
            loans = session.scalars(
                select(Loan).where(
                    Loan.status == LoanStatus.CHECKED_OUT,
                    Loan.due_at < instant,
                )
            )
            return list(loans)

    def _expire_loan_reservation(self, loan_id: UUID) -> bool:
        with self._session_factory() as session:
            item_id = session.scalar(select(Loan.item_id).where(Loan.id == loan_id))
        if item_id is None:
            raise LoanNotFound("Loan does not exist")
        return self.expire_item_reservation(item_id)

    def _expire_reservation_in_session(
        self,
        session: Session,
        item: Item,
        requested_instant: datetime | None,
    ) -> bool:
        reservation = session.scalar(
            select(Loan).where(
                Loan.item_id == item.id,
                Loan.status == LoanStatus.RESERVED,
            )
        )
        if reservation is None:
            if item.status == ItemStatus.RESERVED:
                raise InvalidStateTransition("Reserved item has no active reservation")
            return False

        lock_member(session, reservation.member_id)
        loan = lock_loan(session, reservation.id)
        instant = current_time(self._clock) if requested_instant is None else requested_instant
        if not self._expire_locked_reservation(item, loan, instant):
            return False

        session.flush()
        return True

    def _expire_locked_reservation(
        self,
        item: Item,
        loan: Loan,
        instant: datetime,
    ) -> bool:
        if loan.status == LoanStatus.EXPIRED:
            return True
        if loan.status != LoanStatus.RESERVED or not reservation_is_expired(
            loan.reserved_at,
            instant,
        ):
            return False
        self._mark_reservation_expired(item, loan)
        return True

    @staticmethod
    def _mark_reservation_expired(item: Item, loan: Loan) -> None:
        loan.status = LoanStatus.EXPIRED
        if item.status == ItemStatus.RESERVED:
            require_item_transition(item.status, ItemStatus.AVAILABLE)
            item.status = ItemStatus.AVAILABLE
        elif item.status != ItemStatus.UNDER_MAINTENANCE:
            raise InvalidStateTransition("Expired reservation and item state are inconsistent")

    def _loan_references(self, loan_id: UUID) -> tuple[UUID, UUID]:
        with self._session_factory() as session:
            result = session.execute(
                select(Loan.item_id, Loan.member_id).where(Loan.id == loan_id)
            ).one_or_none()
        if result is None:
            raise LoanNotFound("Loan does not exist")
        return result.item_id, result.member_id

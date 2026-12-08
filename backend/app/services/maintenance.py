import logging
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.domain.clock import Clock, SystemClock
from app.domain.errors import InvalidStateTransition
from app.domain.policies import require_item_transition
from app.models import Item, ItemStatus, Loan, LoanStatus
from app.services._shared import (
    SessionFactory,
    lock_item,
    lock_loan,
    lock_member,
)
from app.services.rentals import RentalService

logger = logging.getLogger(__name__)


class MaintenanceService:
    def __init__(
        self,
        session_factory: SessionFactory = SessionLocal,
        clock: Clock | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock or SystemClock()
        self._rentals = RentalService(session_factory, self._clock)

    def place_under_maintenance(self, item_id: UUID) -> Item:
        self._rentals.expire_item_reservation(item_id)
        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            if item.status == ItemStatus.UNDER_MAINTENANCE:
                return item

            if item.status == ItemStatus.RESERVED:
                reservation = session.scalar(
                    select(Loan).where(
                        Loan.item_id == item.id,
                        Loan.status == LoanStatus.RESERVED,
                    )
                )
                if reservation is None:
                    raise InvalidStateTransition("Reserved item has no active reservation")
                lock_member(session, reservation.member_id)
                loan = lock_loan(session, reservation.id)
                if loan.status != LoanStatus.RESERVED:
                    raise InvalidStateTransition("Reservation is no longer active")
                loan.status = LoanStatus.CANCELLED

            require_item_transition(item.status, ItemStatus.UNDER_MAINTENANCE)
            item.status = ItemStatus.UNDER_MAINTENANCE
            session.flush()
        logger.info("Item placed under maintenance", extra={"item_id": str(item_id)})
        return item

    def release_maintenance(self, item_id: UUID) -> Item:
        self._rentals.expire_item_reservation(item_id)
        with self._session_factory.begin() as session:
            item = lock_item(session, item_id)
            if item.status != ItemStatus.UNDER_MAINTENANCE:
                raise InvalidStateTransition("Item is not under maintenance")

            active_loan_id = session.scalar(
                select(Loan.id)
                .where(
                    Loan.item_id == item.id,
                    Loan.status.in_((LoanStatus.RESERVED, LoanStatus.CHECKED_OUT)),
                )
                .limit(1)
            )
            if active_loan_id is not None:
                raise InvalidStateTransition("Item has an active loan and cannot be released")

            require_item_transition(item.status, ItemStatus.AVAILABLE)
            item.status = ItemStatus.AVAILABLE
            session.flush()
        logger.info("Item maintenance released", extra={"item_id": str(item_id)})
        return item

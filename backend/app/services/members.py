import logging
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.domain.errors import MemberNotFound
from app.models import Member, MemberStatus
from app.services._shared import SessionFactory, lock_member

logger = logging.getLogger(__name__)


class MemberService:
    def __init__(self, session_factory: SessionFactory = SessionLocal) -> None:
        self._session_factory = session_factory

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

    def get_member(self, member_id: UUID) -> Member:
        with self._session_factory.begin() as session:
            member = session.scalar(select(Member).where(Member.id == member_id))
            if member is None:
                raise MemberNotFound("Member does not exist")
            return member

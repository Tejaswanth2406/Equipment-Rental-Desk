from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session, sessionmaker


class MutableClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now_utc(self) -> datetime:
        return self.value

    def set(self, value: datetime) -> None:
        self.value = value


@pytest.fixture
def fixed_clock() -> MutableClock:
    return MutableClock(datetime(2025, 1, 1, 10, 0, tzinfo=UTC))


@pytest.fixture
def service_session_factory(db_session: Session) -> sessionmaker[Session]:
    return sessionmaker(
        bind=db_session.connection(),
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

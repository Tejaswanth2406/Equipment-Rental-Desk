from collections.abc import Iterator

import pytest
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def api_session_factory(db_session: Session) -> Iterator[sessionmaker[Session]]:
    yield sessionmaker(
        bind=db_session.connection(),
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

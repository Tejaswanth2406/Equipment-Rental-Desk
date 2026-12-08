from collections.abc import Iterator

import pytest
from app.core.config import get_settings
from app.db.session import engine
from sqlalchemy.orm import Session


@pytest.fixture
def db_session() -> Iterator[Session]:
    settings = get_settings()
    if settings.environment != "development":
        pytest.fail("PostgreSQL integration tests require ENVIRONMENT=development")
    if engine.dialect.name != "postgresql":
        pytest.fail("PostgreSQL integration tests require PostgreSQL")
    if engine.url.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("PostgreSQL integration tests require a local database")
    if engine.url.database != "equipment_rental":
        pytest.fail("Rollback-safe integration tests require the local equipment_rental database")

    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()

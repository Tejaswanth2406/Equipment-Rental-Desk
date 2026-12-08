from collections.abc import Iterator

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from app.core.config import get_settings
from app.db.session import engine
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture(scope="session")
def concurrency_session_factory() -> Iterator[sessionmaker[Session]]:
    settings = get_settings()
    if (
        settings.environment != "development"
        or engine.dialect.name != "postgresql"
        or engine.url.host not in {"localhost", "127.0.0.1", "::1"}
        or engine.url.database != "equipment_rental"
    ):
        pytest.fail("Concurrency tests require the local equipment_rental development database")

    test_engine = create_engine(
        engine.url.set(database="equipment_rental_m2_test"),
        pool_pre_ping=True,
    )
    with test_engine.connect() as connection:
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one_or_none()
        expected_head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
        if revision != expected_head:
            pytest.fail(
                f"Concurrency test database must be migrated to Alembic head {expected_head}"
            )

    yield sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    test_engine.dispose()

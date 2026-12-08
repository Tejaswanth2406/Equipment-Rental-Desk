from collections.abc import Iterator

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from app.api.dependencies import get_session_factory
from app.core.config import get_settings
from app.db.session import engine
from app.main import app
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


@pytest.fixture
def api_concurrency_session_factory(
    concurrency_session_factory: sessionmaker[Session],
) -> Iterator[sessionmaker[Session]]:
    previous_override = app.dependency_overrides.get(get_session_factory)
    app.dependency_overrides[get_session_factory] = lambda: concurrency_session_factory
    try:
        yield concurrency_session_factory
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_session_factory, None)
        else:
            app.dependency_overrides[get_session_factory] = previous_override

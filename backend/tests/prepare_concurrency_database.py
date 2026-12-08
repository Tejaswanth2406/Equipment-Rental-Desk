import os

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.session import engine
from sqlalchemy import text

TEST_DATABASE = "equipment_rental_m2_test"


def main() -> None:
    settings = get_settings()
    if (
        settings.environment != "development"
        or engine.dialect.name != "postgresql"
        or engine.url.host not in {"localhost", "127.0.0.1", "::1"}
        or engine.url.database != "equipment_rental"
    ):
        raise RuntimeError(
            "Refusing to prepare a test database unless using local equipment_rental development"
        )

    with engine.connect() as connection:
        exists = (
            connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE},
            ).scalar_one_or_none()
            is not None
        )

    if not exists:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.exec_driver_sql(f"CREATE DATABASE {TEST_DATABASE}")

    os.environ["DATABASE_URL"] = engine.url.set(database=TEST_DATABASE).render_as_string(
        hide_password=False
    )
    get_settings.cache_clear()
    command.upgrade(Config("alembic.ini"), "head")
    print(f"Concurrency test database {TEST_DATABASE} is migrated to Alembic head.")


if __name__ == "__main__":
    main()

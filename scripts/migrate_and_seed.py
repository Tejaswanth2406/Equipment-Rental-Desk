import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.seed import seed_database  # noqa: E402


def main() -> None:
    """Apply Alembic migrations to head and run the idempotent demo seed."""
    alembic_config = Config(str(REPO_ROOT / "alembic.ini"))
    command.upgrade(alembic_config, "head")
    seed_database()


if __name__ == "__main__":
    main()

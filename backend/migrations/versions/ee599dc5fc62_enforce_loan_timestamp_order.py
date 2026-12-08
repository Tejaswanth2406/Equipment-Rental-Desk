"""enforce loan timestamp order

Revision ID: ee599dc5fc62
Revises: 084a54011084
Create Date: 2026-12-08 13:43:20.232928

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ee599dc5fc62"
down_revision: str | Sequence[str] | None = "084a54011084"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_check_constraint(
        op.f("ck_loans_checkout_after_reservation"),
        "loans",
        "checked_out_at IS NULL OR checked_out_at >= reserved_at",
    )
    op.create_check_constraint(
        op.f("ck_loans_return_after_checkout"),
        "loans",
        "returned_at IS NULL OR returned_at >= checked_out_at",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_loans_return_after_checkout"),
        "loans",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_loans_checkout_after_reservation"),
        "loans",
        type_="check",
    )

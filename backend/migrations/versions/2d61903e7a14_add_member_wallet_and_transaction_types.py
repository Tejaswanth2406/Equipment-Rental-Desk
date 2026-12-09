"""add member wallet and transaction types

Revision ID: 2d61903e7a14
Revises: ee599dc5fc62
Create Date: 2026-12-09

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2d61903e7a14"
down_revision: str | Sequence[str] | None = "ee599dc5fc62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "members",
        sa.Column(
            "wallet_balance_paise",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_check_constraint(
        op.f("ck_members_wallet_balance_non_negative"),
        "members",
        "wallet_balance_paise >= 0",
    )
    op.add_column(
        "payments",
        sa.Column(
            "transaction_type",
            sa.String(length=20),
            nullable=False,
            server_default="FEE_PAYMENT",
        ),
    )
    op.create_check_constraint(
        op.f("ck_payments_payment_type_valid"),
        "payments",
        "transaction_type IN ('FEE_PAYMENT', 'WALLET_TOP_UP')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_payments_payment_type_valid"), "payments", type_="check")
    op.drop_column("payments", "transaction_type")
    op.drop_constraint(op.f("ck_members_wallet_balance_non_negative"), "members", type_="check")
    op.drop_column("members", "wallet_balance_paise")

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import LoanStatus


class Loan(Base):
    __tablename__ = "loans"

    __table_args__ = (
        CheckConstraint(
            "fee_charged_paise >= 0",
            name="fee_charged_non_negative",
        ),
        CheckConstraint(
            "due_at IS NULL OR checked_out_at IS NOT NULL",
            name="due_date_requires_checkout",
        ),
        CheckConstraint(
            "returned_at IS NULL OR checked_out_at IS NOT NULL",
            name="return_requires_checkout",
        ),
        CheckConstraint(
            "due_at IS NULL OR due_at >= checked_out_at",
            name="due_date_after_checkout",
        ),
        CheckConstraint(
            "checked_out_at IS NULL OR checked_out_at >= reserved_at",
            name="checkout_after_reservation",
        ),
        CheckConstraint(
            "returned_at IS NULL OR returned_at >= checked_out_at",
            name="return_after_checkout",
        ),
        CheckConstraint(
            """
            (
                status = 'RESERVED'
                AND checked_out_at IS NULL
                AND due_at IS NULL
                AND returned_at IS NULL
            )
            OR
            (
                status = 'CHECKED_OUT'
                AND checked_out_at IS NOT NULL
                AND due_at IS NOT NULL
                AND returned_at IS NULL
            )
            OR
            (
                status = 'RETURNED'
                AND checked_out_at IS NOT NULL
                AND due_at IS NOT NULL
                AND returned_at IS NOT NULL
            )
            OR
            (
                status IN ('CANCELLED', 'EXPIRED')
                AND checked_out_at IS NULL
                AND due_at IS NULL
                AND returned_at IS NULL
            )
            """,
            name="status_timestamp_consistency",
        ),
        Index(
            "uq_loans_active_item",
            "item_id",
            unique=True,
            postgresql_where=text("status IN ('RESERVED', 'CHECKED_OUT')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status: Mapped[LoanStatus] = mapped_column(
        Enum(
            LoanStatus,
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum_type: [loan.value for loan in enum_type],
            name="loan_status_valid",
            length=20,
        ),
        nullable=False,
        default=LoanStatus.RESERVED,
        index=True,
    )

    reserved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    checked_out_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    returned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    fee_charged_paise: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

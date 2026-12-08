import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Enum, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import ItemStatus


class Item(Base):
    __tablename__ = "items"

    __table_args__ = (
        CheckConstraint(
            "replacement_value_paise > 0",
            name="replacement_value_positive",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        index=True,
    )

    replacement_value_paise: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    condition_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[ItemStatus] = mapped_column(
        Enum(
            ItemStatus,
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum_type: [item.value for item in enum_type],
            name="item_status_valid",
            length=30,
        ),
        nullable=False,
        default=ItemStatus.AVAILABLE,
        index=True,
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

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.parcels.models import Parcel


class DeliveryHistory(Base):
    __tablename__ = "delivery_history"
    __table_args__ = (
        CheckConstraint(
            "status IN ('created', 'collected', 'in stock', 'in transit', 'delivered')",
            name="status_allowed",
        ),
        Index(
            "ix_delivery_history_parcel_id_change_date_id",
            "parcel_id",
            "change_date",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    parcel_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parcels.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    change_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    parcel: Mapped["Parcel"] = relationship(back_populates="history")

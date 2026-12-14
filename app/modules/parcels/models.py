from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.couriers.models import Courier
    from app.modules.delivery_history.models import DeliveryHistory
    from app.modules.recipients.models import Recipient
    from app.modules.sender_clients.models import SenderClient
    from app.modules.zones.models import Zone


class Parcel(Base):
    __tablename__ = "parcels"
    __table_args__ = (
        CheckConstraint("weight > 0", name="weight_positive"),
        CheckConstraint(
            "status IN ('created', 'collected', 'in stock', 'in transit', 'delivered')",
            name="status_allowed",
        ),
        CheckConstraint(
            "priority IN ('low', 'normal', 'high')", name="priority_allowed"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    weight: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="created",
        server_default="created",
        index=True,
    )
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="normal",
        server_default="normal",
        index=True,
    )
    destination_city: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    courier_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("couriers.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    sender_client_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sender_clients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    recipient_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recipients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    zone_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("zones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    creation_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )

    courier: Mapped["Courier | None"] = relationship(back_populates="parcels")
    sender_client: Mapped["SenderClient"] = relationship(back_populates="parcels")
    recipient: Mapped["Recipient"] = relationship(back_populates="parcels")
    zone: Mapped["Zone"] = relationship(back_populates="parcels")
    history: Mapped[list["DeliveryHistory"]] = relationship(
        back_populates="parcel",
        order_by="(DeliveryHistory.change_date, DeliveryHistory.id)",
        passive_deletes="all",
    )

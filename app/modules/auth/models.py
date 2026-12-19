from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey,
    Index, String, Text, func, true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('GESTIONNAIRE', 'LIVREUR', 'CLIENT_EXPEDITEUR')",
            name="role_allowed",
        ),
        CheckConstraint(
            "(role = 'GESTIONNAIRE' AND sender_client_id IS NULL "
            "AND courier_id IS NULL) OR "
            "(role = 'CLIENT_EXPEDITEUR' AND sender_client_id IS NOT NULL "
            "AND courier_id IS NULL) OR "
            "(role = 'LIVREUR' AND courier_id IS NOT NULL "
            "AND sender_client_id IS NULL)",
            name="role_profile",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true(),
    )
    creation_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
    sender_client_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("sender_clients.id", ondelete="RESTRICT"),
        nullable=True, unique=True,
    )
    courier_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("couriers.id", ondelete="RESTRICT"),
        nullable=True, unique=True,
    )


Index("uq_users_email_normalized", func.lower(User.email), unique=True)
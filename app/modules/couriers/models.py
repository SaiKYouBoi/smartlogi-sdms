from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.parcels.models import Parcel
    from app.modules.zones.models import Zone


class Courier(Base):
    __tablename__ = "couriers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    vehicle: Mapped[str] = mapped_column(String(255), nullable=False)
    zone_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("zones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    zone: Mapped["Zone"] = relationship(back_populates="couriers")
    parcels: Mapped[list["Parcel"]] = relationship(
        back_populates="courier", passive_deletes="all"
    )

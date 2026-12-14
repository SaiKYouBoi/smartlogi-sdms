from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.couriers.models import Courier
    from app.modules.parcels.models import Parcel


class Zone(Base):
    __tablename__ = "zones"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    postal_code: Mapped[str] = mapped_column(Text, nullable=False)

    couriers: Mapped[list["Courier"]] = relationship(
        back_populates="zone", passive_deletes="all"
    )
    parcels: Mapped[list["Parcel"]] = relationship(
        back_populates="zone", passive_deletes="all"
    )

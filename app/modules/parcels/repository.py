from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.modules.couriers.models import Courier
from app.modules.parcels.models import Parcel
from app.modules.parcels.schemas import ParcelListParams
from app.modules.recipients.models import Recipient
from app.modules.sender_clients.models import SenderClient
from app.modules.zones.models import Zone


class ParcelRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, parcel_id: int) -> Parcel | None:
        return self.session.scalar(select(Parcel).where(
            Parcel.id == parcel_id, Parcel.deleted_at.is_(None),
        ))

    def get_including_deleted(self, parcel_id: int) -> Parcel | None:
        return self.session.get(Parcel, parcel_id)

    def get_for_update(self, parcel_id: int) -> Parcel | None:
        return self.session.scalar(
            select(Parcel).where(
                Parcel.id == parcel_id, Parcel.deleted_at.is_(None),
            ).with_for_update()
            .execution_options(populate_existing=True)
        )

    def has_sender(self, record_id: int) -> bool:
        return self.session.get(SenderClient, record_id) is not None

    def has_recipient(self, record_id: int) -> bool:
        return self.session.get(Recipient, record_id) is not None

    def has_zone(self, record_id: int) -> bool:
        return self.session.get(Zone, record_id) is not None




    def add(self, parcel: Parcel) -> Parcel:
        self.session.add(parcel)
        self.session.flush()
        return parcel

    def flush(self) -> None:
        self.session.flush()

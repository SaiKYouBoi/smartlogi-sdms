from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.couriers.models import Courier
from app.modules.parcels.models import Parcel
from app.modules.zones.models import Zone


class ZoneRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, zone_id: int) -> Zone | None:
        return self.session.get(Zone, zone_id)

    def count(self) -> int:
        return self.session.scalar(select(func.count()).select_from(Zone)) or 0

    def list(
        self, *, offset: int, limit: int, sort_by: str, descending: bool,
    ) -> list[Zone]:
        columns = {"id": Zone.id, "name": Zone.name, "postal_code": Zone.postal_code}
        column = columns[sort_by]
        statement = select(Zone).order_by(
            column.desc() if descending else column.asc()
        )
        if sort_by != "id":
            statement = statement.order_by(Zone.id.asc())
        return list(self.session.scalars(statement.offset(offset).limit(limit)))

    def add(self, zone: Zone) -> Zone:
        self.session.add(zone)
        self.session.flush()
        return zone

    def is_referenced(self, zone_id: int) -> bool:
        has_couriers = select(Courier.id).where(Courier.zone_id == zone_id).exists()
        has_parcels = select(Parcel.id).where(Parcel.zone_id == zone_id).exists()
        return bool(self.session.scalar(select(has_couriers | has_parcels)))

    def flush(self) -> None:
        self.session.flush()

    def delete(self, zone: Zone) -> None:
        self.session.delete(zone)
        self.session.flush()
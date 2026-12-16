from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.modules.couriers.models import Courier
from app.modules.parcels.models import Parcel
from app.modules.zones.models import Zone


class CourierRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, courier_id: int) -> Courier | None:
        return self.session.get(Courier, courier_id)

    def get_for_update(self, courier_id: int) -> Courier | None:
        statement = (
            select(Courier).where(Courier.id == courier_id)
            .with_for_update().execution_options(populate_existing=True)
        )
        return self.session.scalar(statement)

    def _filters(
        self, q: str | None, zone_id: int | None,
    ) -> list[ColumnElement[bool]]:
        filters = []
        if q is not None:
            filters.append(or_(*(
                column.icontains(q, autoescape=True)
                for column in (
                    Courier.first_name, Courier.last_name, Courier.phone, Zone.name,
                )
            )))
        if zone_id is not None:
            filters.append(Courier.zone_id == zone_id)
        return filters

    def count(self, *, q: str | None, zone_id: int | None) -> int:
        statement = (
            select(func.count()).select_from(Courier)
            .join(Zone, Courier.zone_id == Zone.id)
            .where(*self._filters(q, zone_id))
        )
        return self.session.scalar(statement) or 0

    def list(
        self, *, q: str | None, zone_id: int | None,
        offset: int, limit: int, sort_by: str, descending: bool,
    ) -> list[Courier]:
        columns = {
            "id": Courier.id, "first_name": Courier.first_name,
            "last_name": Courier.last_name, "phone": Courier.phone,
            "vehicle": Courier.vehicle, "zone_id": Courier.zone_id,
        }
        column = columns[sort_by]
        statement = (
            select(Courier).join(Zone, Courier.zone_id == Zone.id)
            .where(*self._filters(q, zone_id))
            .order_by(column.desc() if descending else column.asc())
        )
        if sort_by != "id":
            statement = statement.order_by(Courier.id.asc())
        return list(self.session.scalars(statement.offset(offset).limit(limit)))

    def has_parcels(self, courier_id: int) -> bool:
        return bool(self.session.scalar(select(
            select(Parcel.id).where(Parcel.courier_id == courier_id).exists()
        )))

    def add(self, courier: Courier) -> Courier:
        self.session.add(courier)
        self.session.flush()
        return courier

    def flush(self) -> None:
        self.session.flush()

    def delete(self, courier: Courier) -> None:
        self.session.delete(courier)
        self.session.flush()
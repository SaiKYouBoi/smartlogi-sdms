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

    def _query(
        self, params: ParcelListParams, scope: ColumnElement[bool] | None,
    ) -> Select[tuple[Parcel]]:
        statement = (
            select(Parcel)
            .join(SenderClient, Parcel.sender_client_id == SenderClient.id)
            .join(Recipient, Parcel.recipient_id == Recipient.id)
            .outerjoin(Courier, Parcel.courier_id == Courier.id)
            .where(Parcel.deleted_at.is_(None))
        )
        if scope is not None:
            statement = statement.where(scope)
        for name in ("status", "priority", "zone_id"):
            value = getattr(params, name)
            if value is not None:
                statement = statement.where(getattr(Parcel, name) == value)
        if params.destination_city is not None:
            statement = statement.where(
                func.lower(Parcel.destination_city) == params.destination_city.lower()
            )
        if params.q is not None:
            matches = [
                column.icontains(params.q, autoescape=True)
                for column in (
                    Parcel.description, Parcel.destination_city,
                    SenderClient.first_name, SenderClient.last_name,
                    Recipient.first_name, Recipient.last_name,
                    Courier.first_name, Courier.last_name,
                )
            ]
            if params.q.isascii() and params.q.isdecimal() and len(params.q) <= 19:
                number = int(params.q)
                if 0 < number <= 9223372036854775807:
                    matches.append(Parcel.id == number)
            statement = statement.where(or_(*matches))
        return statement

    def count(self, params: ParcelListParams, scope: ColumnElement[bool] | None) -> int:
        return self.session.scalar(
            select(func.count()).select_from(self._query(params, scope).subquery())
        ) or 0

    def list(
        self, params: ParcelListParams, scope: ColumnElement[bool] | None,
    ) -> list[Parcel]:
        columns = {
            "id": Parcel.id, "creation_date": Parcel.creation_date,
            "weight": Parcel.weight, "destination_city": Parcel.destination_city,
            "status": Parcel.status,
            "priority": case({"high": 0, "normal": 1, "low": 2}, value=Parcel.priority),
        }
        column = columns[params.sort_by]
        statement = self._query(params, scope).order_by(
            column.desc() if params.sort_order == "desc" else column.asc()
        )
        if params.sort_by != "id":
            statement = statement.order_by(Parcel.id.asc())
        return list(self.session.scalars(
            statement.offset(params.offset).limit(params.page_size)
        ))

    def add(self, parcel: Parcel) -> Parcel:
        self.session.add(parcel)
        self.session.flush()
        return parcel

    def flush(self) -> None:
        self.session.flush()

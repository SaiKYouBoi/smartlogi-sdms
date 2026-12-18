from datetime import datetime
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.delivery_types import ParcelStatus
from app.modules.delivery_history.models import DeliveryHistory
from app.modules.delivery_history.schemas import HistoryListParams
from app.modules.parcels.models import Parcel


@dataclass(frozen=True)
class TrackingSnapshot:
    status: str
    destination_city: str
    last_update_date: datetime | None


class HistoryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def tracking_snapshot(self, parcel_id: int) -> TrackingSnapshot | None:
        latest_date = (
            select(DeliveryHistory.change_date)
            .where(DeliveryHistory.parcel_id == Parcel.id)
            .order_by(DeliveryHistory.change_date.desc(), DeliveryHistory.id.desc())
            .limit(1).correlate(Parcel).scalar_subquery()
        )
        row = self.session.execute(
            select(Parcel.status, Parcel.destination_city, latest_date)
            .where(Parcel.id == parcel_id, Parcel.deleted_at.is_(None))
        ).one_or_none()
        if row is None:
            return None
        return TrackingSnapshot(
            status=row[0], destination_city=row[1], last_update_date=row[2],
        )

    def append(
        self, *, parcel_id: int, status: ParcelStatus,
        changed_at: datetime, comment: str | None = None,
    ) -> DeliveryHistory:
        entry = DeliveryHistory(
            parcel_id=parcel_id, status=status, change_date=changed_at, comment=comment,
        )
        self.session.add(entry)
        self.session.flush()
        return entry

    def latest(self, parcel_id: int) -> DeliveryHistory | None:
        return self.session.scalar(
            select(DeliveryHistory).where(DeliveryHistory.parcel_id == parcel_id)
            .order_by(DeliveryHistory.change_date.desc(), DeliveryHistory.id.desc())
            .limit(1)
        )

    def count(self, parcel_id: int) -> int:
        return self.session.scalar(
            select(func.count()).select_from(DeliveryHistory)
            .where(DeliveryHistory.parcel_id == parcel_id)
        ) or 0

    def list(self, parcel_id: int, params: HistoryListParams) -> list[DeliveryHistory]:
        descending = params.sort_order == "desc"
        time_order = (
            DeliveryHistory.change_date.desc() if descending
            else DeliveryHistory.change_date.asc()
        )
        id_order = DeliveryHistory.id.desc() if descending else DeliveryHistory.id.asc()
        return list(self.session.scalars(
            select(DeliveryHistory).where(DeliveryHistory.parcel_id == parcel_id)
            .order_by(time_order, id_order).offset(params.offset).limit(params.page_size)
        ))

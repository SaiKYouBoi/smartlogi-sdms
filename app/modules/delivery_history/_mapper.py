from app.modules.delivery_history.models import DeliveryHistory
from app.modules.delivery_history.schemas import HistoryRead, TrackingRead
from app.modules.delivery_history.repository import TrackingSnapshot


def to_history_read(entry: DeliveryHistory) -> HistoryRead:
    return HistoryRead(
        id=entry.id, parcel_id=entry.parcel_id, status=entry.status,
        change_date=entry.change_date, comment=entry.comment,
    )


def to_tracking_read(snapshot: TrackingSnapshot) -> TrackingRead:
    if snapshot.last_update_date is None:
        raise RuntimeError("Parcel history is missing.")
    return TrackingRead(
        status=snapshot.status, last_update_date=snapshot.last_update_date,
        destination_city=snapshot.destination_city,
    )
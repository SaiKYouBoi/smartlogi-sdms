import logging
from datetime import datetime, timezone

from app.core.actors import CurrentActor, ForbiddenError, require_role
from app.core.delivery_types import NEXT_STATUS
from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.modules.delivery_history._mapper import to_history_read, to_tracking_read
from app.modules.delivery_history.repository import HistoryRepository
from app.modules.delivery_history.schemas import (
    HistoryListParams, HistoryRead, StatusChange, TrackingRead,
)
from app.modules.parcels._mapper import to_parcel_read
from app.modules.parcels.models import Parcel
from app.modules.parcels.repository import ParcelRepository
from app.modules.parcels.schemas import ParcelRead


logger = logging.getLogger(__name__)


class HistoryService:
    def __init__(self, history: HistoryRepository, parcels: ParcelRepository) -> None:
        self.history = history
        self.parcels = parcels

    def _require(self, parcel_id: int, *, lock: bool = False) -> Parcel:
        parcel = (
            self.parcels.get_for_update(parcel_id) if lock
            else self.parcels.get(parcel_id)
        )
        if parcel is None:
            raise NotFoundError("Parcel was not found.")
        return parcel

    def list_history(
        self, parcel_id: int, params: HistoryListParams, actor: CurrentActor,
    ) -> Page[HistoryRead]:
        require_role(actor, "manager")
        if self.parcels.get_including_deleted(parcel_id) is None:
            raise NotFoundError("Parcel was not found.")
        total = self.history.count(parcel_id)
        entries = self.history.list(parcel_id, params)
        return Page[HistoryRead](
            items=[to_history_read(entry) for entry in entries],
            page=params.page, page_size=params.page_size, total=total,
        )

    def track(self, parcel_id: int) -> TrackingRead:
        snapshot = self.history.tracking_snapshot(parcel_id)
        if snapshot is None:
            raise NotFoundError("Parcel was not found.")
        return to_tracking_read(snapshot)

    def change_status(
        self, parcel_id: int, data: StatusChange, actor: CurrentActor,
    ) -> ParcelRead:
        if actor.role not in {"manager", "courier"}:
            raise ForbiddenError("This operation is not permitted for your role.")
        changed = False
        with self.parcels.session.begin():
            # A status change needs only a parcel lock; it never locks a courier.
            parcel = self._require(parcel_id, lock=True)
            if actor.role == "courier" and parcel.courier_id != actor.courier_id:
                raise NotFoundError("Parcel was not found.")
            old_status = parcel.status
            if data.status != old_status:
                if data.expected_status != old_status:
                    raise ConflictError("Parcel status changed; reload before retrying.")
                if NEXT_STATUS.get(old_status) != data.status:
                    raise ConflictError("This status transition is not allowed.")
                latest = self.history.latest(parcel.id)
                if latest is None or latest.status != old_status:
                    raise ConflictError("Parcel history is inconsistent; request a review.")
                timestamp = max(datetime.now(timezone.utc), latest.change_date)
                parcel.status = data.status
                self.parcels.flush()
                self.history.append(
                    parcel_id=parcel.id, status=data.status,
                    changed_at=timestamp, comment=data.comment,
                )
                changed = True
            result = to_parcel_read(parcel)
        if changed:
            logger.info(
                "parcel_status_changed id=%s actor=%s role=%s old_status=%s status=%s",
                result.id, actor.subject, actor.role, old_status, result.status,
            )
        return result

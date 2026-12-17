import logging
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql.elements import ColumnElement

from app.core.actors import CurrentActor, ForbiddenError, require_role
from app.core.database_errors import is_foreign_key_violation
from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.modules.couriers.repository import CourierRepository
from app.modules.delivery_history.repository import HistoryRepository
from app.modules.parcels._mapper import to_parcel_read
from app.modules.parcels.models import Parcel
from app.modules.parcels.repository import ParcelRepository
from app.modules.parcels.schemas import (
    ManagerParcelCreate, ParcelAssignment, ParcelCreate, ParcelListParams,
    ParcelRead, ParcelUpdate,
)
from app.modules.recipients.models import Recipient
from app.modules.recipients.repository import RecipientRepository


logger = logging.getLogger(__name__)
REFERENCE_CONSTRAINTS = {
    "fk_parcels_sender_client_id_sender_clients",
    "fk_parcels_recipient_id_recipients", "fk_parcels_zone_id_zones",
}


class ParcelService:
    def __init__(
        self, repository: ParcelRepository, couriers: CourierRepository,
        history: HistoryRepository,
    ) -> None:
        self.repository = repository
        self.couriers = couriers
        self.history = history

    def _require(self, parcel_id: int, *, lock: bool = False) -> Parcel:
        parcel = (
            self.repository.get_for_update(parcel_id) if lock
            else self.repository.get(parcel_id)
        )
        if parcel is None:
            raise NotFoundError("Parcel was not found.")
        return parcel

    def _validate_destination(self, recipient_id: int, zone_id: int) -> None:
        if not self.repository.has_recipient(recipient_id):
            raise NotFoundError("Recipient was not found.")
        if not self.repository.has_zone(zone_id):
            raise NotFoundError("Zone was not found.")

    def get(self, parcel_id: int, actor: CurrentActor) -> ParcelRead:
        parcel = self._require(parcel_id)
        allowed = (
            actor.role == "manager"
            or (actor.role == "sender" and actor.sender_client_id == parcel.sender_client_id)
            or (actor.role == "courier" and actor.courier_id == parcel.courier_id)
        )
        if not allowed:
            raise NotFoundError("Parcel was not found.")
        return to_parcel_read(parcel)

    def _page(
        self, params: ParcelListParams, scope: ColumnElement[bool] | None,
    ) -> Page[ParcelRead]:
        total = self.repository.count(params, scope)
        parcels = self.repository.list(params, scope)
        return Page[ParcelRead](
            items=[to_parcel_read(parcel) for parcel in parcels],
            page=params.page, page_size=params.page_size, total=total,
        )

    def list_all(self, params: ParcelListParams, actor: CurrentActor) -> Page[ParcelRead]:
        require_role(actor, "manager")
        return self._page(params, None)

    def list_mine(self, params: ParcelListParams, actor: CurrentActor) -> Page[ParcelRead]:
        if actor.role == "sender":
            scope = Parcel.sender_client_id == actor.sender_client_id
        elif actor.role == "courier":
            scope = Parcel.courier_id == actor.courier_id
        else:
            raise ForbiddenError("Personal parcels are for senders and couriers.")
        return self._page(params, scope)







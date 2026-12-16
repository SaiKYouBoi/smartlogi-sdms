import logging

from sqlalchemy.exc import IntegrityError

from app.core.database_errors import is_foreign_key_violation
from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.modules.couriers._mapper import to_courier_read
from app.modules.couriers.models import Courier
from app.modules.couriers.repository import CourierRepository
from app.modules.couriers.schemas import (
    CourierCreate, CourierListParams, CourierRead, CourierUpdate,
)
from app.modules.zones.repository import ZoneRepository


logger = logging.getLogger(__name__)
ZONE_CONSTRAINTS = {"fk_couriers_zone_id_zones"}
PARCEL_CONSTRAINTS = {
    "fk_parcels_courier_id_couriers", "fk_users_courier_id_couriers",
}


class CourierService:
    def __init__(
        self, repository: CourierRepository, zones: ZoneRepository,
    ) -> None:
        self.repository = repository
        self.zones = zones

    def _require(self, courier_id: int, *, lock: bool = False) -> Courier:
        courier = (
            self.repository.get_for_update(courier_id) if lock
            else self.repository.get(courier_id)
        )
        if courier is None:
            raise NotFoundError(f"Courier {courier_id} was not found.")
        return courier

    def _require_zone(self, zone_id: int) -> None:
        if self.zones.get(zone_id) is None:
            raise NotFoundError(f"Zone {zone_id} was not found.")

    def get(self, courier_id: int) -> CourierRead:
        return to_courier_read(self._require(courier_id))

    def list(self, params: CourierListParams) -> Page[CourierRead]:
        total = self.repository.count(q=params.q, zone_id=params.zone_id)
        couriers = self.repository.list(
            q=params.q, zone_id=params.zone_id,
            offset=params.offset, limit=params.page_size,
            sort_by=params.sort_by, descending=params.sort_order == "desc",
        )
        return Page[CourierRead](
            items=[to_courier_read(courier) for courier in couriers],
            page=params.page, page_size=params.page_size, total=total,
        )

    def create(self, data: CourierCreate) -> CourierRead:
        try:
            with self.repository.session.begin():
                self._require_zone(data.zone_id)
                courier = self.repository.add(Courier(**data.model_dump()))
                result = to_courier_read(courier)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc, ZONE_CONSTRAINTS):
                raise ConflictError("The selected zone no longer exists.") from None
            raise
        logger.info("courier_created id=%s zone_id=%s", result.id, result.zone_id)
        return result

    def update(self, courier_id: int, data: CourierUpdate) -> CourierRead:
        changes = data.model_dump(exclude_unset=True)
        try:
            with self.repository.session.begin():
                courier = self._require(courier_id, lock=True)
                old_zone_id = courier.zone_id
                new_zone_id = changes.get("zone_id", old_zone_id)
                if new_zone_id != old_zone_id:
                    self._require_zone(new_zone_id)
                    if self.repository.has_parcels(courier_id):
                        raise ConflictError(
                            "Courier coverage cannot change while parcels reference it."
                        )
                for field, value in changes.items():
                    setattr(courier, field, value)
                self.repository.flush()
                result = to_courier_read(courier)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc, ZONE_CONSTRAINTS):
                raise ConflictError("The selected zone no longer exists.") from None
            raise
        logger.info(
            "courier_updated id=%s old_zone_id=%s zone_id=%s",
            result.id, old_zone_id, result.zone_id,
        )
        return result

    def delete(self, courier_id: int) -> None:
        message = "Courier is referenced by a parcel or account and cannot be deleted."
        try:
            with self.repository.session.begin():
                courier = self._require(courier_id, lock=True)
                if self.repository.has_parcels(courier_id):
                    raise ConflictError(message)
                self.repository.delete(courier)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc, PARCEL_CONSTRAINTS):
                raise ConflictError(message) from None
            raise
        logger.info("courier_deleted id=%s", courier_id)
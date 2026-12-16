import logging

from sqlalchemy.exc import IntegrityError

from app.core.database_errors import is_foreign_key_violation
from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.modules.zones._mapper import to_zone_read
from app.modules.zones.models import Zone
from app.modules.zones.repository import ZoneRepository
from app.modules.zones.schemas import ZoneCreate, ZoneListParams, ZoneRead, ZoneUpdate


logger = logging.getLogger(__name__)
ZONE_REFERENCE_CONSTRAINTS = {
    "fk_couriers_zone_id_zones", "fk_parcels_zone_id_zones",
}


class ZoneService:
    def __init__(self, repository: ZoneRepository) -> None:
        self.repository = repository

    def _require(self, zone_id: int) -> Zone:
        zone = self.repository.get(zone_id)
        if zone is None:
            raise NotFoundError(f"Zone {zone_id} was not found.")
        return zone

    def get_zone(self, zone_id: int) -> ZoneRead:
        return to_zone_read(self._require(zone_id))

    def list_zones(self, params: ZoneListParams) -> Page[ZoneRead]:
        total = self.repository.count()
        zones = self.repository.list(
            offset=params.offset, limit=params.page_size,
            sort_by=params.sort_by, descending=params.sort_order == "desc",
        )
        return Page[ZoneRead](
            items=[to_zone_read(zone) for zone in zones],
            page=params.page, page_size=params.page_size, total=total,
        )

    def create_zone(self, data: ZoneCreate) -> ZoneRead:
        with self.repository.session.begin():
            zone = self.repository.add(Zone(**data.model_dump()))
            result = to_zone_read(zone)
        logger.info("zone_created id=%s", result.id)
        return result

    def update_zone(self, zone_id: int, data: ZoneUpdate) -> ZoneRead:
        with self.repository.session.begin():
            zone = self._require(zone_id)
            for field, value in data.model_dump(exclude_unset=True).items():
                setattr(zone, field, value)
            self.repository.flush()
            result = to_zone_read(zone)
        logger.info("zone_updated id=%s", result.id)
        return result

    def delete_zone(self, zone_id: int) -> None:
        message = "Zone is referenced by a courier or parcel and cannot be deleted."
        try:
            with self.repository.session.begin():
                zone = self._require(zone_id)
                if self.repository.is_referenced(zone_id):
                    raise ConflictError(message)
                self.repository.delete(zone)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc, ZONE_REFERENCE_CONSTRAINTS):
                raise ConflictError(message) from None
            raise
        logger.info("zone_deleted id=%s", zone_id)
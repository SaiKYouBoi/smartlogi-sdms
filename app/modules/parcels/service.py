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

    def create(self, data: ParcelCreate, actor: CurrentActor) -> ParcelRead:
        require_role(actor, "sender")
        sender_id = actor.sender_client_id
        assert sender_id is not None  # Validated by CurrentActor.
        return self._create_for_sender(data, sender_id)

    def create_for_sender(
        self, data: ManagerParcelCreate, actor: CurrentActor,
    ) -> ParcelRead:
        require_role(actor, "manager")
        request = ParcelCreate.model_validate(
            data.model_dump(exclude={"sender_client_id"})
        )
        return self._create_for_sender(request, data.sender_client_id)

    def _create_for_sender(self, data: ParcelCreate, sender_id: int) -> ParcelRead:
        try:
            with self.repository.session.begin():
                if not self.repository.has_sender(sender_id):
                    raise NotFoundError("Sender was not found.")
                recipient_id = data.recipient_id
                if data.recipient is not None:
                    recipient = RecipientRepository(self.repository.session).add(
                        Recipient(**data.recipient.model_dump())
                    )
                    recipient_id = recipient.id
                assert recipient_id is not None
                self._validate_destination(recipient_id, data.zone_id)
                timestamp = datetime.now(timezone.utc)
                parcel = self.repository.add(Parcel(
                    **data.model_dump(exclude={"recipient", "recipient_id"}),
                    recipient_id=recipient_id, sender_client_id=sender_id,
                    courier_id=None, status="created", creation_date=timestamp,
                ))
                self.history.append(
                    parcel_id=parcel.id, status="created", changed_at=timestamp,
                )
                result = to_parcel_read(parcel)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc, REFERENCE_CONSTRAINTS):
                raise ConflictError("A referenced record is no longer available.") from None
            raise
        logger.info("parcel_created id=%s sender_client_id=%s", result.id, sender_id)
        return result

    def assign(
        self, parcel_id: int, data: ParcelAssignment, actor: CurrentActor,
    ) -> ParcelRead:
        require_role(actor, "manager")
        changed = False
        with self.repository.session.begin():
            # Follow SDM-11: courier first, then parcel; never the reverse.
            courier = self.couriers.get_for_update(data.courier_id)
            if courier is None:
                raise NotFoundError("Courier was not found.")
            parcel = self._require(parcel_id, lock=True)
            if courier.zone_id != parcel.zone_id:
                raise ConflictError("The courier does not cover the parcel's zone.")
            if parcel.courier_id != courier.id:
                if parcel.status == "delivered":
                    raise ConflictError("Delivered parcels cannot be reassigned.")
                parcel.courier_id = courier.id
                self.repository.flush()
                changed = True
            result = to_parcel_read(parcel)
        if changed:
            logger.info("parcel_assigned id=%s courier_id=%s", result.id, result.courier_id)
        return result

    def update(
        self, parcel_id: int, data: ParcelUpdate, actor: CurrentActor,
    ) -> ParcelRead:
        require_role(actor, "manager")
        changes = data.model_dump(exclude_unset=True)
        try:
            with self.repository.session.begin():
                # Discover the lock set without holding a parcel lock yet.
                snapshot = self._require(parcel_id)
                observed_courier_id = snapshot.courier_id
                courier = None
                if observed_courier_id is not None:
                    courier = self.couriers.get_for_update(observed_courier_id)
                    if courier is None:
                        raise ConflictError("Assignment changed; reload and retry.")
                parcel = self._require(parcel_id, lock=True)
                if parcel.courier_id != observed_courier_id:
                    raise ConflictError("Assignment changed; reload and retry.")
                if parcel.status != "created":
                    raise ConflictError("Parcel details can only be corrected before collection.")
                recipient_id = changes.get("recipient_id", parcel.recipient_id)
                zone_id = changes.get("zone_id", parcel.zone_id)
                self._validate_destination(recipient_id, zone_id)
                if courier is not None and courier.zone_id != zone_id:
                    raise ConflictError("The new zone is incompatible with the assigned courier.")
                for field, value in changes.items():
                    setattr(parcel, field, value)
                self.repository.flush()
                result = to_parcel_read(parcel)
        except IntegrityError as exc:
            if is_foreign_key_violation(exc, REFERENCE_CONSTRAINTS):
                raise ConflictError("A referenced record is no longer available.") from None
            raise
        logger.info("parcel_corrected id=%s", result.id)
        return result

    def delete(self, parcel_id: int, actor: CurrentActor) -> None:
        require_role(actor, "manager")
        with self.repository.session.begin():
            parcel = self._require(parcel_id, lock=True)
            parcel.deleted_at = datetime.now(timezone.utc)
            self.repository.flush()
        logger.info("parcel_deleted id=%s actor=%s", parcel_id, actor.subject)

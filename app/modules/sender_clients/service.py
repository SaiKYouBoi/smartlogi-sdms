import logging

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.modules.sender_clients._mapper import to_sender_client_read
from app.modules.sender_clients.models import SenderClient
from app.modules.sender_clients.repository import SenderClientRepository
from app.modules.sender_clients.schemas import (
    SenderClientCreate, SenderClientListParams,
    SenderClientRead, SenderClientUpdate,
)


logger = logging.getLogger(__name__)
REFERENCE_CONSTRAINTS = {
    "fk_parcels_sender_client_id_sender_clients",
    "fk_users_sender_client_id_sender_clients",
}


class SenderClientService:
    def __init__(self, repository: SenderClientRepository) -> None:
        self.repository = repository

    def _require(self, record_id: int) -> SenderClient:
        record = self.repository.get(record_id)
        if record is None:
            raise NotFoundError(f"Sender client {record_id} was not found.")
        return record

    def get(self, record_id: int) -> SenderClientRead:
        return to_sender_client_read(self._require(record_id))

    def list(self, params: SenderClientListParams) -> Page[SenderClientRead]:
        total = self.repository.count(params.q)
        records = self.repository.list(
            q=params.q, offset=params.offset, limit=params.page_size,
            sort_by=params.sort_by, descending=params.sort_order == "desc",
        )
        return Page[SenderClientRead](
            items=[to_sender_client_read(record) for record in records],
            page=params.page, page_size=params.page_size, total=total,
        )

    def create(self, data: SenderClientCreate) -> SenderClientRead:
        with self.repository.session.begin():
            record = self.repository.add(SenderClient(**data.model_dump()))
            result = to_sender_client_read(record)
        logger.info("sender_client_created id=%s", result.id)
        return result

    def update(
        self, record_id: int, data: SenderClientUpdate,
    ) -> SenderClientRead:
        with self.repository.session.begin():
            record = self._require(record_id)
            for field, value in data.model_dump(exclude_unset=True).items():
                setattr(record, field, value)
            self.repository.flush()
            result = to_sender_client_read(record)
        logger.info("sender_client_updated id=%s", result.id)
        return result

    def delete(self, record_id: int) -> None:
        message = "Sender client is referenced by a parcel or account and cannot be deleted."
        try:
            with self.repository.session.begin():
                record = self._require(record_id)
                if self.repository.has_parcels(record_id):
                    raise ConflictError(message)
                self.repository.delete(record)
        except IntegrityError as exc:
            diagnostic = getattr(exc.orig, "diag", None)
            if (
                getattr(exc.orig, "sqlstate", None) == "23503"
                and getattr(diagnostic, "constraint_name", None)
                in REFERENCE_CONSTRAINTS
            ):
                raise ConflictError(message) from None
            raise
        logger.info("sender_client_deleted id=%s", record_id)
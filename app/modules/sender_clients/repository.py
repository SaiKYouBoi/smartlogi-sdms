from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.modules.parcels.models import Parcel
from app.modules.sender_clients.models import SenderClient


class SenderClientRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, record_id: int) -> SenderClient | None:
        return self.session.get(SenderClient, record_id)

    def _filters(self, q: str | None) -> list[ColumnElement[bool]]:
        if q is None:
            return []
        return [or_(*(
            column.icontains(q, autoescape=True)
            for column in (
                SenderClient.first_name, SenderClient.last_name,
                SenderClient.phone, SenderClient.email, SenderClient.address,
            )
        ))]

    def count(self, q: str | None) -> int:
        statement = (
            select(func.count()).select_from(SenderClient)
            .where(*self._filters(q))
        )
        return self.session.scalar(statement) or 0

    def list(
        self, *, q: str | None, offset: int, limit: int,
        sort_by: str, descending: bool,
    ) -> list[SenderClient]:
        columns = {
            "id": SenderClient.id,
            "first_name": SenderClient.first_name,
            "last_name": SenderClient.last_name,
            "email": SenderClient.email,
            "phone": SenderClient.phone,
            "address": SenderClient.address,
        }
        column = columns[sort_by]
        ordering = column.desc() if descending else column.asc()
        statement = (
            select(SenderClient).where(*self._filters(q)).order_by(ordering)
        )
        if sort_by != "id":
            statement = statement.order_by(SenderClient.id.asc())
        return list(self.session.scalars(statement.offset(offset).limit(limit)))

    def add(self, record: SenderClient) -> SenderClient:
        self.session.add(record)
        self.session.flush()
        return record

    def has_parcels(self, record_id: int) -> bool:
        statement = select(
            select(Parcel.id)
            .where(Parcel.sender_client_id == record_id)
            .exists()
        )
        return bool(self.session.scalar(statement))

    def flush(self) -> None:
        self.session.flush()

    def delete(self, record: SenderClient) -> None:
        self.session.delete(record)
        self.session.flush()
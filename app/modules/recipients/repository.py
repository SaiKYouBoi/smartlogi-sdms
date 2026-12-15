from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.modules.parcels.models import Parcel
from app.modules.recipients.models import Recipient


class RecipientRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, record_id: int) -> Recipient | None:
        return self.session.get(Recipient, record_id)

    def _filters(self, q: str | None) -> list[ColumnElement[bool]]:
        if q is None:
            return []
        return [or_(*(
            column.icontains(q, autoescape=True)
            for column in (
                Recipient.first_name, Recipient.last_name,
                Recipient.phone, Recipient.email, Recipient.address,
            )
        ))]

    def count(self, q: str | None) -> int:
        statement = (
            select(func.count()).select_from(Recipient)
            .where(*self._filters(q))
        )
        return self.session.scalar(statement) or 0

    def list(
        self, *, q: str | None, offset: int, limit: int,
        sort_by: str, descending: bool,
    ) -> list[Recipient]:
        columns = {
            "id": Recipient.id,
            "first_name": Recipient.first_name,
            "last_name": Recipient.last_name,
            "email": Recipient.email,
            "phone": Recipient.phone,
            "address": Recipient.address,
        }
        column = columns[sort_by]
        ordering = column.desc() if descending else column.asc()
        statement = (
            select(Recipient).where(*self._filters(q)).order_by(ordering)
        )
        if sort_by != "id":
            statement = statement.order_by(Recipient.id.asc())
        return list(self.session.scalars(statement.offset(offset).limit(limit)))

    def add(self, record: Recipient) -> Recipient:
        self.session.add(record)
        self.session.flush()
        return record

    def has_parcels(self, record_id: int) -> bool:
        statement = select(
            select(Parcel.id)
            .where(Parcel.recipient_id == record_id)
            .exists()
        )
        return bool(self.session.scalar(statement))

    def flush(self) -> None:
        self.session.flush()

    def delete(self, record: Recipient) -> None:
        self.session.delete(record)
        self.session.flush()
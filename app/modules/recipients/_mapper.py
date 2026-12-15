from app.modules.recipients.models import Recipient
from app.modules.recipients.schemas import RecipientRead


def to_recipient_read(record: Recipient) -> RecipientRead:
    return RecipientRead(
        id=record.id,
        first_name=record.first_name,
        last_name=record.last_name,
        email=record.email,
        phone=record.phone,
        address=record.address,
    )
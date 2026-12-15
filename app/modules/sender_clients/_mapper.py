from app.modules.sender_clients.models import SenderClient
from app.modules.sender_clients.schemas import SenderClientRead


def to_sender_client_read(record: SenderClient) -> SenderClientRead:
    return SenderClientRead(
        id=record.id,
        first_name=record.first_name,
        last_name=record.last_name,
        email=record.email,
        phone=record.phone,
        address=record.address,
    )
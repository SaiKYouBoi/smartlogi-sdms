from app.modules.parcels.models import Parcel
from app.modules.parcels.schemas import ParcelRead


def to_parcel_read(parcel: Parcel) -> ParcelRead:
    return ParcelRead(
        id=parcel.id,
        description=parcel.description,
        weight=parcel.weight,
        status=parcel.status,
        priority=parcel.priority,
        destination_city=parcel.destination_city,
        sender_client_id=parcel.sender_client_id,
        recipient_id=parcel.recipient_id,
        zone_id=parcel.zone_id,
        courier_id=parcel.courier_id,
        creation_date=parcel.creation_date,
    )
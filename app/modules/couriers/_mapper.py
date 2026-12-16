from app.modules.couriers.models import Courier
from app.modules.couriers.schemas import CourierRead


def to_courier_read(courier: Courier) -> CourierRead:
    return CourierRead(
        id=courier.id,
        first_name=courier.first_name,
        last_name=courier.last_name,
        phone=courier.phone,
        vehicle=courier.vehicle,
        zone_id=courier.zone_id,
    )
"""Register all seven ORM models for relationships and migrations."""

from app.modules.couriers.models import Courier
from app.modules.delivery_history.models import DeliveryHistory
from app.modules.parcels.models import Parcel
from app.modules.recipients.models import Recipient
from app.modules.sender_clients.models import SenderClient
from app.modules.zones.models import Zone
from app.modules.auth.models import User

__all__ = ["Courier", "DeliveryHistory", "Parcel", "Recipient", "SenderClient", "Zone", "User"]
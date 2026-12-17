from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.delivery_types import ParcelPriority, ParcelStatus
from app.core.pagination import PaginationParams
from app.modules.recipients.schemas import RecipientCreate


Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
City = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Weight = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=3)]
RecordId = Annotated[int, Field(gt=0, strict=True)]
SearchTerm = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class ParcelCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: Description
    weight: Weight
    priority: ParcelPriority = "normal"
    destination_city: City
    recipient_id: RecordId | None = None
    recipient: RecipientCreate | None = None
    zone_id: RecordId

    @model_validator(mode="after")
    def require_recipient(self) -> Self:
        if (self.recipient_id is None) == (self.recipient is None):
            raise ValueError("Supply either recipient_id or recipient details.")
        return self


class ParcelUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: Description | None = None
    weight: Weight | None = None
    priority: ParcelPriority | None = None
    destination_city: City | None = None
    recipient_id: RecordId | None = None
    zone_id: RecordId | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one editable parcel field.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Parcel fields cannot be null.")
        return self


class ManagerParcelCreate(ParcelCreate):
    sender_client_id: RecordId


class ParcelAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    courier_id: RecordId


class ParcelRead(BaseModel):
    id: int
    description: str
    weight: Decimal
    status: ParcelStatus
    priority: ParcelPriority
    destination_city: str
    sender_client_id: int
    recipient_id: int
    zone_id: int
    courier_id: int | None
    creation_date: datetime


class ParcelListParams(PaginationParams):
    sort_by: Literal[
        "id", "creation_date", "weight", "priority", "destination_city", "status"
    ] = "creation_date"
    status: ParcelStatus | None = None
    priority: ParcelPriority | None = None
    zone_id: int | None = Field(default=None, gt=0)
    destination_city: City | None = None
    q: SearchTerm | None = None

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.core.delivery_types import ParcelStatus
from app.core.pagination import PaginationParams


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_status: ParcelStatus
    status: ParcelStatus
    comment: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ] | None = None


class HistoryRead(BaseModel):
    id: int
    parcel_id: int
    status: ParcelStatus
    change_date: datetime
    comment: str | None


class HistoryListParams(PaginationParams):
    sort_by: Literal["change_date"] = "change_date"


class TrackingRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: ParcelStatus
    last_update_date: datetime
    destination_city: str
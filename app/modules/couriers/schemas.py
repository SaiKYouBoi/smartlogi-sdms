from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel, ConfigDict, Field, StringConstraints, model_validator,
)

from app.core.pagination import PaginationParams


Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Phone = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)
]
Vehicle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]
SearchTerm = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
ZoneId = Annotated[int, Field(gt=0, strict=True)]


class CourierCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: Name
    last_name: Name
    phone: Phone
    vehicle: Vehicle
    zone_id: ZoneId


class CourierUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: Name | None = None
    last_name: Name | None = None
    phone: Phone | None = None
    vehicle: Vehicle | None = None
    zone_id: ZoneId | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one courier field.")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Courier fields cannot be null.")
        return self


class CourierRead(BaseModel):
    id: int
    first_name: str
    last_name: str
    phone: str
    vehicle: str
    zone_id: int


class CourierListParams(PaginationParams):
    sort_by: Literal[
        "id", "first_name", "last_name", "phone", "vehicle", "zone_id"
    ] = "id"
    q: SearchTerm | None = None
    zone_id: int | None = Field(default=None, gt=0)
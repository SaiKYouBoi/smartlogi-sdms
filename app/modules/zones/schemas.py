from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.core.pagination import PaginationParams


ZoneName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
PostalCode = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)
]


class ZoneCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: ZoneName
    postal_code: PostalCode


class ZoneUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: ZoneName | None = None
    postal_code: PostalCode | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one zone field.")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Zone fields cannot be null.")
        return self


class ZoneRead(BaseModel):
    id: int
    name: str
    postal_code: str


class ZoneListParams(PaginationParams):
    sort_by: Literal["id", "name", "postal_code"] = "id"
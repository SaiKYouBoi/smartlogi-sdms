from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel, ConfigDict, EmailStr, Field, StringConstraints,
    field_validator, model_validator,
)

from app.core.pagination import PaginationParams


Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Phone = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Address = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
SearchTerm = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Email = Annotated[EmailStr, Field(max_length=255)]


class ContactInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("email", mode="before", check_fields=False)
    @classmethod
    def trim_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SenderClientCreate(ContactInput):
    first_name: Name
    last_name: Name
    email: Email
    phone: Phone
    address: Address


class SenderClientUpdate(ContactInput):
    first_name: Name | None = None
    last_name: Name | None = None
    email: Email | None = None
    phone: Phone | None = None
    address: Address | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one contact field.")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Contact fields cannot be null.")
        return self


class SenderClientRead(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str
    phone: str
    address: str


class SenderClientListParams(PaginationParams):
    sort_by: Literal[
        "id", "first_name", "last_name", "email", "phone", "address"
    ] = "id"
    q: SearchTerm | None = None
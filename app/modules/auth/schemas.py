from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr,
    Field, SecretStr, StrictBool, model_validator,
)

from app.core.pagination import PaginationParams
from app.modules.auth.roles import Role
from app.modules.couriers.schemas import CourierRead
from app.modules.sender_clients.schemas import (
    Address, Name, Phone, SenderClientRead,
)


def trim_email(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def lowercase_email(value: str) -> str:
    return str(value).lower()


def password_text(value: object) -> object:
    if not isinstance(value, (str, SecretStr)):
        raise ValueError("Password must be a string.")
    return value


Email = Annotated[
    EmailStr, Field(max_length=255), BeforeValidator(trim_email),
    AfterValidator(lowercase_email),
]
NewPassword = Annotated[
    SecretStr, Field(min_length=12, max_length=128),
    BeforeValidator(password_text),
]
LoginPassword = Annotated[
    SecretStr, Field(max_length=128), BeforeValidator(password_text),
]
RecordId = Annotated[int, Field(gt=0, le=9223372036854775807, strict=True)]


class InputSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class RegisterRequest(InputSchema):
    email: Email
    password: NewPassword
    first_name: Name
    last_name: Name
    phone: Phone
    address: Address


class LoginRequest(InputSchema):
    email: Email
    password: LoginPassword


class ManagerCreate(InputSchema):
    email: Email
    password: NewPassword


class CourierAccountCreate(ManagerCreate):
    courier_id: RecordId


class CourierAccountUpdate(InputSchema):
    email: Email | None = None
    password: NewPassword | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one account field.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Account fields cannot be null.")
        return self


class AccountListParams(PaginationParams):
    sort_by: Literal["id", "email", "creation_date"] = "id"


class UserRead(BaseModel):
    id: int
    email: str
    role: Role
    is_active: bool
    creation_date: datetime
    sender_client_id: int | None
    courier_id: int | None


class CurrentUser(UserRead):
    model_config = ConfigDict(frozen=True)


class MeRead(BaseModel):
    user: UserRead
    sender_client: SenderClientRead | None = None
    courier: CourierRead | None = None


class TokenRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
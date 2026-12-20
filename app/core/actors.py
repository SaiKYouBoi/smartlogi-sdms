from typing import Annotated, Literal, Self

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.exceptions import ForbiddenError
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.roles import Role
from app.modules.auth.schemas import CurrentUser


class CurrentActor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    subject: str = Field(min_length=1)
    role: Literal["manager", "sender", "courier"]
    sender_client_id: int | None = Field(default=None, gt=0, strict=True)
    courier_id: int | None = Field(default=None, gt=0, strict=True)

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if not self.subject.strip():
            raise ValueError("Actor subject cannot be blank.")
        valid = {
            "manager": self.sender_client_id is None and self.courier_id is None,
            "sender": self.sender_client_id is not None and self.courier_id is None,
            "courier": self.courier_id is not None and self.sender_client_id is None,
        }
        if not valid[self.role]:
            raise ValueError("Actor role and business identity do not match.")
        return self


ROLE_TO_ACTOR = {
    Role.GESTIONNAIRE: "manager",
    Role.CLIENT_EXPEDITEUR: "sender",
    Role.LIVREUR: "courier",
}


def get_current_actor(
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> CurrentActor:
    return CurrentActor(
        subject=str(user.id), role=ROLE_TO_ACTOR[user.role],
        sender_client_id=user.sender_client_id, courier_id=user.courier_id,
    )


ActorDep = Annotated[CurrentActor, Depends(get_current_actor)]


def require_role(actor: CurrentActor, role: str) -> None:
    if actor.role != role:
        raise ForbiddenError("This operation is not permitted for your role.")
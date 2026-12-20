from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.auth.dependencies import AccountServiceDep, require_roles
from app.modules.auth.roles import Role
from app.modules.auth.schemas import (
    AccountListParams, CourierAccountCreate, CourierAccountUpdate, UserRead,
)


router = APIRouter(
    dependencies=[Depends(require_roles(Role.GESTIONNAIRE))],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 500)},
)
UserId = Annotated[int, Path(gt=0, le=9223372036854775807)]


@router.post("", response_model=UserRead, status_code=201)
def create_account(data: CourierAccountCreate, service: AccountServiceDep) -> UserRead:
    return service.create(data)


@router.get("", response_model=Page[UserRead])
def list_accounts(
    service: AccountServiceDep, params: Annotated[AccountListParams, Query()],
) -> Page[UserRead]:
    return service.list(params)


@router.get("/{user_id}", response_model=UserRead)
def get_account(user_id: UserId, service: AccountServiceDep) -> UserRead:
    return service.get(user_id)


@router.patch("/{user_id}", response_model=UserRead)
def update_account(
    user_id: UserId, data: CourierAccountUpdate, service: AccountServiceDep,
) -> UserRead:
    return service.update(user_id, data)
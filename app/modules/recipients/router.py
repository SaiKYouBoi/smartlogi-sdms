from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.recipients.dependencies import RecipientServiceDep
from app.modules.recipients.schemas import (
    RecipientCreate, RecipientListParams,
    RecipientRead, RecipientUpdate,
)


router = APIRouter(responses={
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
})


@router.post("", response_model=RecipientRead, status_code=201)
def create_recipient(
    data: RecipientCreate, service: RecipientServiceDep,
) -> RecipientRead:
    return service.create(data)


@router.get("", response_model=Page[RecipientRead])
def list_recipients(
    service: RecipientServiceDep,
    params: Annotated[RecipientListParams, Query()],
) -> Page[RecipientRead]:
    return service.list(params)


@router.get("/{record_id}", response_model=RecipientRead)
def get_recipient(
    record_id: Annotated[int, Path(gt=0)], service: RecipientServiceDep,
) -> RecipientRead:
    return service.get(record_id)


@router.patch(
    "/{record_id}", response_model=RecipientRead,
    description="Supply at least one contact field. Explicit nulls are rejected.",
)
def update_recipient(
    record_id: Annotated[int, Path(gt=0)],
    data: RecipientUpdate, service: RecipientServiceDep,
) -> RecipientRead:
    return service.update(record_id, data)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipient(
    record_id: Annotated[int, Path(gt=0)], service: RecipientServiceDep,
) -> Response:
    service.delete(record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
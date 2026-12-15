from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.sender_clients.dependencies import SenderClientServiceDep
from app.modules.sender_clients.schemas import (
    SenderClientCreate, SenderClientListParams,
    SenderClientRead, SenderClientUpdate,
)


router = APIRouter(responses={
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
})


@router.post("", response_model=SenderClientRead, status_code=201)
def create_sender_client(
    data: SenderClientCreate, service: SenderClientServiceDep,
) -> SenderClientRead:
    return service.create(data)


@router.get("", response_model=Page[SenderClientRead])
def list_sender_clients(
    service: SenderClientServiceDep,
    params: Annotated[SenderClientListParams, Query()],
) -> Page[SenderClientRead]:
    return service.list(params)


@router.get("/{record_id}", response_model=SenderClientRead)
def get_sender_client(
    record_id: Annotated[int, Path(gt=0)], service: SenderClientServiceDep,
) -> SenderClientRead:
    return service.get(record_id)


@router.patch(
    "/{record_id}", response_model=SenderClientRead,
    description="Supply at least one contact field. Explicit nulls are rejected.",
)
def update_sender_client(
    record_id: Annotated[int, Path(gt=0)],
    data: SenderClientUpdate, service: SenderClientServiceDep,
) -> SenderClientRead:
    return service.update(record_id, data)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sender_client(
    record_id: Annotated[int, Path(gt=0)], service: SenderClientServiceDep,
) -> Response:
    service.delete(record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
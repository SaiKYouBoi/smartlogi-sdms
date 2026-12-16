from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.couriers.dependencies import CourierServiceDep
from app.modules.couriers.schemas import (
    CourierCreate, CourierListParams, CourierRead, CourierUpdate,
)


router = APIRouter(responses={
    404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
    422: {"model": ErrorResponse}, 500: {"model": ErrorResponse},
})


@router.post("", response_model=CourierRead, status_code=201)
def create_courier(data: CourierCreate, service: CourierServiceDep) -> CourierRead:
    return service.create(data)


@router.get("", response_model=Page[CourierRead])
def list_couriers(
    service: CourierServiceDep, params: Annotated[CourierListParams, Query()],
) -> Page[CourierRead]:
    return service.list(params)


@router.get("/{courier_id}", response_model=CourierRead)
def get_courier(
    courier_id: Annotated[int, Path(gt=0)], service: CourierServiceDep,
) -> CourierRead:
    return service.get(courier_id)


@router.patch(
    "/{courier_id}", response_model=CourierRead,
    description=(
        "Supply at least one courier field; explicit nulls are rejected. "
        "Changing zone is blocked while any parcel references this courier."
    ),
)
def update_courier(
    courier_id: Annotated[int, Path(gt=0)],
    data: CourierUpdate, service: CourierServiceDep,
) -> CourierRead:
    return service.update(courier_id, data)


@router.delete("/{courier_id}", status_code=204)
def delete_courier(
    courier_id: Annotated[int, Path(gt=0)], service: CourierServiceDep,
) -> Response:
    service.delete(courier_id)
    return Response(status_code=204)
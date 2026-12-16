from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.zones.dependencies import ZoneServiceDep
from app.modules.zones.schemas import ZoneCreate, ZoneListParams, ZoneRead, ZoneUpdate


router = APIRouter(responses={
    404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
    422: {"model": ErrorResponse}, 500: {"model": ErrorResponse},
})


@router.post("", response_model=ZoneRead, status_code=201)
def create_zone(data: ZoneCreate, service: ZoneServiceDep) -> ZoneRead:
    return service.create_zone(data)


@router.get("", response_model=Page[ZoneRead])
def list_zones(
    service: ZoneServiceDep, params: Annotated[ZoneListParams, Query()],
) -> Page[ZoneRead]:
    return service.list_zones(params)


@router.get("/{zone_id}", response_model=ZoneRead)
def get_zone(
    zone_id: Annotated[int, Path(gt=0)], service: ZoneServiceDep,
) -> ZoneRead:
    return service.get_zone(zone_id)


@router.patch(
    "/{zone_id}", response_model=ZoneRead,
    description="Supply at least one zone field. Explicit nulls are rejected.",
)
def update_zone(
    zone_id: Annotated[int, Path(gt=0)], data: ZoneUpdate, service: ZoneServiceDep,
) -> ZoneRead:
    return service.update_zone(zone_id, data)


@router.delete("/{zone_id}", status_code=204)
def delete_zone(
    zone_id: Annotated[int, Path(gt=0)], service: ZoneServiceDep,
) -> Response:
    service.delete_zone(zone_id)
    return Response(status_code=204)
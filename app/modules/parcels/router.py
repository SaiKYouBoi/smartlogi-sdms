from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.core.actors import ActorDep
from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.auth.dependencies import require_roles
from app.modules.auth.roles import Role
from app.modules.parcels.dependencies import ParcelServiceDep
from app.modules.parcels.schemas import (
    ManagerParcelCreate, ParcelAssignment, ParcelCreate, ParcelListParams,
    ParcelRead, ParcelUpdate,
)
from app.modules.zones.dependencies import ZoneServiceDep
from app.modules.zones.schemas import ZoneListParams, ZoneRead


ERRORS = {code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 500)}
router = APIRouter(responses=ERRORS)
me_router = APIRouter(responses=ERRORS)


@me_router.get("/zones", response_model=Page[ZoneRead],
               dependencies=[Depends(require_roles(Role.CLIENT_EXPEDITEUR))])
def list_delivery_zones(
    service: ZoneServiceDep, params: Annotated[ZoneListParams, Query()],
) -> Page[ZoneRead]:
    return service.list_zones(params)


@router.post("", response_model=ParcelRead, status_code=201,
             dependencies=[Depends(require_roles(Role.CLIENT_EXPEDITEUR))])
def create_parcel(data: ParcelCreate, actor: ActorDep, service: ParcelServiceDep) -> ParcelRead:
    return service.create(data, actor)


@router.post("/for-sender", response_model=ParcelRead, status_code=201,
             dependencies=[Depends(require_roles(Role.GESTIONNAIRE))])
def create_for_sender(
    data: ManagerParcelCreate, actor: ActorDep, service: ParcelServiceDep,
) -> ParcelRead:
    return service.create_for_sender(data, actor)


@router.get("", response_model=Page[ParcelRead],
            dependencies=[Depends(require_roles(Role.GESTIONNAIRE))])
def list_parcels(
    actor: ActorDep, service: ParcelServiceDep,
    params: Annotated[ParcelListParams, Query()],
) -> Page[ParcelRead]:
    return service.list_all(params, actor)


@me_router.get("/parcels", response_model=Page[ParcelRead],
               dependencies=[Depends(require_roles(Role.CLIENT_EXPEDITEUR, Role.LIVREUR))])
def list_my_parcels(
    actor: ActorDep, service: ParcelServiceDep,
    params: Annotated[ParcelListParams, Query()],
) -> Page[ParcelRead]:
    return service.list_mine(params, actor)


@router.get("/{parcel_id}", response_model=ParcelRead,
            dependencies=[Depends(require_roles(*Role))])
def get_parcel(
    parcel_id: Annotated[int, Path(gt=0)], actor: ActorDep, service: ParcelServiceDep,
) -> ParcelRead:
    return service.get(parcel_id, actor)


@router.put("/{parcel_id}/assignment", response_model=ParcelRead,
            dependencies=[Depends(require_roles(Role.GESTIONNAIRE))])
def assign_parcel(
    parcel_id: Annotated[int, Path(gt=0)], data: ParcelAssignment,
    actor: ActorDep, service: ParcelServiceDep,
) -> ParcelRead:
    return service.assign(parcel_id, data, actor)


@router.patch(
    "/{parcel_id}", response_model=ParcelRead,
    description="Manager corrections before collection; nonempty body, no nulls.",
    dependencies=[Depends(require_roles(Role.GESTIONNAIRE))],
)
def update_parcel(
    parcel_id: Annotated[int, Path(gt=0)], data: ParcelUpdate,
    actor: ActorDep, service: ParcelServiceDep,
) -> ParcelRead:
    return service.update(parcel_id, data, actor)


@router.delete(
    "/{parcel_id}", status_code=204,
    description="Archive an erroneous parcel. Managers can still read its history.",
    dependencies=[Depends(require_roles(Role.GESTIONNAIRE))],
)
def delete_parcel(
    parcel_id: Annotated[int, Path(gt=0)], actor: ActorDep, service: ParcelServiceDep,
) -> None:
    service.delete(parcel_id, actor)

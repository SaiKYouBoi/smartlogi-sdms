from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.core.actors import ActorDep
from app.core.pagination import Page
from app.core.schemas import ErrorResponse
from app.modules.auth.dependencies import require_roles
from app.modules.auth.roles import Role
from app.modules.delivery_history.dependencies import HistoryServiceDep
from app.modules.delivery_history.schemas import (
    HistoryListParams, HistoryRead, StatusChange, TrackingRead,
)
from app.modules.parcels.schemas import ParcelRead


router = APIRouter(responses={
    code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 500)
})
tracking_router = APIRouter(prefix="/public/colis", tags=["Public tracking"], responses={
    code: {"model": ErrorResponse} for code in (404, 422, 500)
})


@router.get("/{parcel_id}/history", response_model=Page[HistoryRead],
            dependencies=[Depends(require_roles(Role.GESTIONNAIRE))])
def get_history(
    parcel_id: Annotated[int, Path(gt=0)], actor: ActorDep,
    service: HistoryServiceDep, params: Annotated[HistoryListParams, Query()],
) -> Page[HistoryRead]:
    return service.list_history(parcel_id, params, actor)


@router.patch("/{parcel_id}/status", response_model=ParcelRead,
              dependencies=[Depends(require_roles(Role.GESTIONNAIRE, Role.LIVREUR))])
def change_status(
    parcel_id: Annotated[int, Path(gt=0)], data: StatusChange,
    actor: ActorDep, service: HistoryServiceDep,
) -> ParcelRead:
    return service.change_status(parcel_id, data, actor)


@tracking_router.get("/{id}/statut", response_model=TrackingRead)
def track_parcel(
    parcel_id: Annotated[int, Path(alias="id", gt=0, le=9223372036854775807)],
    service: HistoryServiceDep,
) -> TrackingRead:
    return service.track(parcel_id)
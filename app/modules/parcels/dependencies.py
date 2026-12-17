from typing import Annotated

from fastapi import Depends

from app.core.dependencies import DbSession
from app.modules.couriers.repository import CourierRepository
from app.modules.delivery_history.repository import HistoryRepository
from app.modules.parcels.repository import ParcelRepository
from app.modules.parcels.service import ParcelService


def get_parcel_service(session: DbSession) -> ParcelService:
    return ParcelService(
        ParcelRepository(session), CourierRepository(session), HistoryRepository(session),
    )


ParcelServiceDep = Annotated[ParcelService, Depends(get_parcel_service)]
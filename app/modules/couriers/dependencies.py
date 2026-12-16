from typing import Annotated

from fastapi import Depends

from app.core.dependencies import DbSession
from app.modules.couriers.repository import CourierRepository
from app.modules.couriers.service import CourierService
from app.modules.zones.repository import ZoneRepository


def get_courier_service(session: DbSession) -> CourierService:
    return CourierService(CourierRepository(session), ZoneRepository(session))


CourierServiceDep = Annotated[CourierService, Depends(get_courier_service)]
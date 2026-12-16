from typing import Annotated

from fastapi import Depends

from app.core.dependencies import DbSession
from app.modules.zones.repository import ZoneRepository
from app.modules.zones.service import ZoneService


def get_zone_service(session: DbSession) -> ZoneService:
    return ZoneService(ZoneRepository(session))


ZoneServiceDep = Annotated[ZoneService, Depends(get_zone_service)]
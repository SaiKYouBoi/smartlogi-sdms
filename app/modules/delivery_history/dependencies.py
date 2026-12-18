from typing import Annotated

from fastapi import Depends

from app.core.dependencies import DbSession
from app.modules.delivery_history.repository import HistoryRepository
from app.modules.delivery_history.service import HistoryService
from app.modules.parcels.repository import ParcelRepository


def get_history_service(session: DbSession) -> HistoryService:
    return HistoryService(HistoryRepository(session), ParcelRepository(session))


HistoryServiceDep = Annotated[HistoryService, Depends(get_history_service)]
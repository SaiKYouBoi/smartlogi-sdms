from typing import Annotated

from fastapi import Depends

from app.core.dependencies import DbSession
from app.modules.sender_clients.repository import SenderClientRepository
from app.modules.sender_clients.service import SenderClientService


def get_sender_client_service(session: DbSession) -> SenderClientService:
    return SenderClientService(SenderClientRepository(session))


SenderClientServiceDep = Annotated[
    SenderClientService, Depends(get_sender_client_service)
]
from typing import Annotated

from fastapi import Depends

from app.core.dependencies import DbSession
from app.modules.recipients.repository import RecipientRepository
from app.modules.recipients.service import RecipientService


def get_recipient_service(session: DbSession) -> RecipientService:
    return RecipientService(RecipientRepository(session))


RecipientServiceDep = Annotated[
    RecipientService, Depends(get_recipient_service)
]
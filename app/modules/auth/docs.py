from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError
from app.modules.auth._mapper import to_current_user
from app.modules.auth.dependencies import get_identity_db
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import CurrentUser, LoginRequest
from app.modules.auth.service import IdentityService


# Browser documentation only. Business APIs continue to require JWT Bearer.
basic = HTTPBasic(auto_error=False)


def get_docs_user(
    credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)],
    session: Annotated[Session, Depends(get_identity_db)],
) -> CurrentUser:
    try:
        if credentials is None:
            raise AuthenticationError()
        data = LoginRequest(
            email=credentials.username, password=credentials.password,
        )
        user = IdentityService(UserRepository(session)).authenticate_password(data)
        return to_current_user(user)
    except (AuthenticationError, ValidationError):
        raise HTTPException(
            status_code=401, detail="Documentation authentication required.",
            headers={"WWW-Authenticate": 'Basic realm="SmartLogi docs"'},
        ) from None
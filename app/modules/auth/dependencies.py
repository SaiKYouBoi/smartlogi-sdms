from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.dependencies import DbSession
from app.core.exceptions import AuthenticationError, ForbiddenError
from app.modules.auth._mapper import to_current_user
from app.modules.auth.repository import UserRepository
from app.modules.auth.roles import Role
from app.modules.auth.schemas import CurrentUser
from app.modules.auth.service import AuthService, CourierAccountService, IdentityService


bearer = HTTPBearer(auto_error=False)


def get_identity_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer)
    ],
    session: Annotated[Session, Depends(get_identity_db)],
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError()
    user = IdentityService(UserRepository(session)).authenticate_token(
        credentials.credentials
    )
    return to_current_user(user)


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_roles(*allowed: Role) -> Callable[..., CurrentUser]:
    if not allowed:
        raise ValueError("At least one allowed role is required.")

    def check(user: CurrentUserDep) -> CurrentUser:
        if user.role not in allowed:
            raise ForbiddenError("This operation is not permitted for your role.")
        return user

    return check


def get_auth_service(session: DbSession) -> AuthService:
    return AuthService(UserRepository(session))


def get_account_service(session: DbSession) -> CourierAccountService:
    return CourierAccountService(UserRepository(session))


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
AccountServiceDep = Annotated[CourierAccountService, Depends(get_account_service)]
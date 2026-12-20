import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError
from app.core.pagination import Page
from app.modules.auth._mapper import to_current_user, to_user_read
from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.roles import Role
from app.modules.auth.schemas import (
    AccountListParams, CourierAccountCreate, CourierAccountUpdate,
    CurrentUser, LoginRequest, ManagerCreate, MeRead, RegisterRequest,
    TokenRead, UserRead,
)
from app.modules.auth.security import (
    create_access_token, decode_access_token, dummy_hash,
    hash_password, verify_password,
)
from app.modules.couriers._mapper import to_courier_read
from app.modules.sender_clients._mapper import to_sender_client_read
from app.modules.sender_clients.models import SenderClient
from app.modules.sender_clients.repository import SenderClientRepository


logger = logging.getLogger(__name__)


@contextmanager
def account_conflicts() -> Iterator[None]:
    # Put this outside session.begin(): rollback happens before translation.
    try:
        yield
    except IntegrityError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if state == "23505" and name == "uq_users_email_normalized":
            raise ConflictError("An account already uses this email.") from None
        if state == "23505" and name in {
            "uq_users_sender_client_id", "uq_users_courier_id",
        }:
            raise ConflictError("The business profile already has an account.") from None
        if state == "23503" and name in {
            "fk_users_sender_client_id_sender_clients",
            "fk_users_courier_id_couriers",
        }:
            raise ConflictError("The business profile is no longer available.") from None
        raise


class IdentityService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    def require_active(self, user: User | None) -> User:
        if user is None or not user.is_active:
            raise AuthenticationError()
        if user.role == Role.GESTIONNAIRE:
            valid = user.sender_client_id is None and user.courier_id is None
        elif user.role == Role.CLIENT_EXPEDITEUR:
            valid = (
                user.sender_client_id is not None and user.courier_id is None
                and self.repository.get_sender(user.sender_client_id) is not None
            )
        elif user.role == Role.LIVREUR:
            valid = (
                user.courier_id is not None and user.sender_client_id is None
                and self.repository.get_courier(user.courier_id) is not None
            )
        else:
            valid = False
        if not valid:
            raise AuthenticationError()
        return user

    def authenticate_token(self, token: str) -> User:
        claims = decode_access_token(token)
        user = self.require_active(self.repository.get(claims.user_id))
        if user.role != claims.role:
            raise AuthenticationError()
        return user

    def authenticate_password(self, data: LoginRequest) -> User:
        user = self.repository.by_email(str(data.email))
        stored_hash = user.password_hash if user is not None else dummy_hash()
        valid = verify_password(data.password.get_secret_value(), stored_hash)
        if not valid:
            raise AuthenticationError()
        return self.require_active(user)


class AuthService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    def register(self, data: RegisterRequest) -> UserRead:
        encoded = hash_password(data.password.get_secret_value())
        with account_conflicts(), self.repository.session.begin():
            sender = SenderClientRepository(self.repository.session).add(
                SenderClient(**data.model_dump(exclude={"password"}))
            )
            user = self.repository.add(User(
                email=str(data.email), password_hash=encoded,
                role=Role.CLIENT_EXPEDITEUR, is_active=True,
                sender_client_id=sender.id, courier_id=None,
            ))
            result = to_user_read(user)
        logger.info("user_registered id=%s", result.id)
        return result

    def login(self, data: LoginRequest) -> TokenRead:
        user = IdentityService(self.repository).authenticate_password(data)
        return TokenRead(access_token=create_access_token(to_current_user(user)))

    def me(self, identity: CurrentUser) -> MeRead:
        # This is a read-only business session; no nested write transaction.
        user = IdentityService(self.repository).require_active(
            self.repository.get(identity.id)
        )
        if user.role != identity.role:
            raise AuthenticationError()
        sender = (
            self.repository.get_sender(user.sender_client_id)
            if user.sender_client_id is not None else None
        )
        courier = (
            self.repository.get_courier(user.courier_id)
            if user.courier_id is not None else None
        )
        return MeRead(
            user=to_user_read(user),
            sender_client=to_sender_client_read(sender) if sender else None,
            courier=to_courier_read(courier) if courier else None,
        )

    def bootstrap_manager(self, data: ManagerCreate) -> UserRead:
        encoded = hash_password(data.password.get_secret_value())
        with account_conflicts(), self.repository.session.begin():
            self.repository.lock_manager_bootstrap()
            if self.repository.manager_exists():
                raise ConflictError("A manager already exists.")
            user = self.repository.add(User(
                email=str(data.email), password_hash=encoded,
                role=Role.GESTIONNAIRE, is_active=True,
                sender_client_id=None, courier_id=None,
            ))
            result = to_user_read(user)
        logger.info("manager_bootstrapped id=%s", result.id)
        return result


class CourierAccountService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    def _require(self, user_id: int, *, lock: bool = False) -> User:
        user = (
            self.repository.get_for_update(user_id) if lock
            else self.repository.get(user_id)
        )
        if user is None or user.role != Role.LIVREUR:
            raise NotFoundError("Courier account was not found.")
        return user

    def create(self, data: CourierAccountCreate) -> UserRead:
        encoded = hash_password(data.password.get_secret_value())
        with account_conflicts(), self.repository.session.begin():
            if self.repository.get_courier(data.courier_id) is None:
                raise NotFoundError("Courier was not found.")
            user = self.repository.add(User(
                email=str(data.email), password_hash=encoded,
                role=Role.LIVREUR, is_active=True,
                sender_client_id=None, courier_id=data.courier_id,
            ))
            result = to_user_read(user)
        logger.info("courier_account_created id=%s", result.id)
        return result

    def get(self, user_id: int) -> UserRead:
        return to_user_read(self._require(user_id))

    def list(self, params: AccountListParams) -> Page[UserRead]:
        total = self.repository.count_couriers()
        users = self.repository.list_couriers(params)
        return Page[UserRead](
            items=[to_user_read(user) for user in users], total=total,
            page=params.page, page_size=params.page_size,
        )

    def update(self, user_id: int, data: CourierAccountUpdate) -> UserRead:
        encoded = (
            hash_password(data.password.get_secret_value())
            if data.password is not None else None
        )
        with account_conflicts(), self.repository.session.begin():
            user = self._require(user_id, lock=True)
            if data.email is not None:
                user.email = str(data.email)
            if data.is_active is not None:
                user.is_active = data.is_active
            if encoded is not None:
                user.password_hash = encoded
            self.repository.flush()
            result = to_user_read(user)
        logger.info("courier_account_updated id=%s", result.id)
        return result
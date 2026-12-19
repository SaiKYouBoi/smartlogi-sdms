from app.modules.auth.models import User
from app.modules.auth.schemas import CurrentUser, UserRead


def to_user_read(user: User) -> UserRead:
    return UserRead(
        id=user.id, email=user.email, role=user.role,
        is_active=user.is_active, creation_date=user.creation_date,
        sender_client_id=user.sender_client_id, courier_id=user.courier_id,
    )


def to_current_user(user: User) -> CurrentUser:
    return CurrentUser(
        id=user.id, email=user.email, role=user.role,
        is_active=user.is_active, creation_date=user.creation_date,
        sender_client_id=user.sender_client_id, courier_id=user.courier_id,
    )
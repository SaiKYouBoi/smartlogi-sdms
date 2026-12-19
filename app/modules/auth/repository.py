from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.auth.schemas import AccountListParams
from app.modules.couriers.models import Courier
from app.modules.sender_clients.models import SenderClient


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_for_update(self, user_id: int) -> User | None:
        return self.session.scalar(
            select(User).where(User.id == user_id).with_for_update()
            .execution_options(populate_existing=True)
        )

    def by_email(self, email: str) -> User | None:
        return self.session.scalar(
            select(User).where(func.lower(User.email) == email.lower())
        )

    def get_sender(self, sender_id: int) -> SenderClient | None:
        return self.session.get(SenderClient, sender_id)

    def get_courier(self, courier_id: int) -> Courier | None:
        return self.session.get(Courier, courier_id)

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        return user

    def flush(self) -> None:
        self.session.flush()





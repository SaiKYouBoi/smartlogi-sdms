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

    def count_couriers(self) -> int:
        return self.session.scalar(
            select(func.count()).select_from(User)
            .where(User.role == Role.LIVREUR)
        ) or 0

    def list_couriers(self, params: AccountListParams) -> list[User]:
        column = {
            "id": User.id, "email": User.email,
            "creation_date": User.creation_date,
        }[params.sort_by]
        ordering = column.desc() if params.sort_order == "desc" else column.asc()
        return list(self.session.scalars(
            select(User).where(User.role == Role.LIVREUR)
            .order_by(ordering, User.id.asc())
            .offset(params.offset).limit(params.page_size)
        ))

    def lock_manager_bootstrap(self) -> None:
        # Fixed application namespace/key; all bootstrap invocations use it.
        self.session.execute(text("SELECT pg_advisory_xact_lock(8301, 1)"))

    def manager_exists(self) -> bool:
        return bool(self.session.scalar(select(
            select(User.id).where(User.role == Role.GESTIONNAIRE).exists()
        )))
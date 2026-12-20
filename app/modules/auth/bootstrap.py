from getpass import getpass

from pydantic import ValidationError

from app.core.database import SessionLocal
from app.core.exceptions import ConflictError
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import ManagerCreate
from app.modules.auth.service import AuthService


def main() -> None:
    email = input("Manager email: ")
    password = getpass("Manager password (12-128 characters): ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    try:
        data = ManagerCreate(email=email, password=password)
    except ValidationError:
        raise SystemExit("Invalid email or password length.") from None
    try:
        with SessionLocal() as session:
            user = AuthService(UserRepository(session)).bootstrap_manager(data)
    except ConflictError as exc:
        raise SystemExit(exc.message) from None
    print(f"Created manager account {user.id}.")


if __name__ == "__main__":
    main()
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.auth.schemas import CourierAccountCreate, CourierAccountUpdate, ManagerCreate
from app.modules.auth.service import AuthService, CourierAccountService, account_conflicts


def test_manager_bootstrap_and_duplicate():
    repository = MagicMock()
    repository.manager_exists.return_value = False
    def add(user):
        user.id = 1
        user.creation_date = datetime.now(timezone.utc)
        return user
    repository.add.side_effect = add
    service = AuthService(repository)
    data = ManagerCreate(email="manager@example.com", password="A-test-password-123")
    result = service.bootstrap_manager(data)
    assert result.role == Role.GESTIONNAIRE
    assert repository.add.call_args.args[0].password_hash.startswith("$argon2")
    repository.manager_exists.return_value = True
    with pytest.raises(ConflictError):
        service.bootstrap_manager(data)


def test_courier_account_missing_profile_and_wrong_role():
    repository = MagicMock()
    service = CourierAccountService(repository)
    repository.get_courier.return_value = None
    data = CourierAccountCreate(email="courier@example.com", password="A-test-password-123", courier_id=1)
    with pytest.raises(NotFoundError):
        service.create(data)
    repository.get.return_value = None
    with pytest.raises(NotFoundError):
        service.get(1)
    repository.get_for_update.return_value = User(role=Role.GESTIONNAIRE)
    with pytest.raises(NotFoundError):
        service.update(1, CourierAccountUpdate(is_active=False))





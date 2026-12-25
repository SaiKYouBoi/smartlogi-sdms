from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import jwt
import pytest

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.modules.auth._mapper import to_current_user, to_user_read
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.auth.security import create_access_token, decode_access_token, hash_password, verify_password
from app.modules.auth.service import IdentityService


def user(**changes):
    return User(**(dict(id=1, email="sender@example.com", role=Role.CLIENT_EXPEDITEUR,
                       password_hash="not exposed", is_active=True,
                       sender_client_id=2, courier_id=None,
                       creation_date=datetime.now(timezone.utc)) | changes))


def test_password_hashing():
    encoded = hash_password("A-test-password-123")
    assert encoded != "A-test-password-123"
    assert encoded.startswith("$argon2")
    assert verify_password("A-test-password-123", encoded)
    assert not verify_password("incorrect", encoded)
    assert not verify_password("anything", "invalid stored hash")


def test_valid_token_and_explicit_user_mapping():
    model = user()
    identity = to_current_user(model)
    claims = decode_access_token(create_access_token(identity))
    assert claims.user_id == model.id
    assert claims.role == model.role
    assert set(to_user_read(model).model_dump()) == {
        "id", "email", "role", "is_active", "creation_date", "sender_client_id", "courier_id",
    }









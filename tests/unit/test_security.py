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


@pytest.mark.parametrize("changes", [
    {"exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
    {"sub": "invalid"}, {"sub": "0"}, {"sub": "9223372036854775808"},
    {"role": "ADMIN"}, {"exp": "9999999999"},
])
def test_invalid_claims_and_expiration(changes):
    claims = dict(sub="1", role=Role.GESTIONNAIRE.value,
                  exp=datetime.now(timezone.utc) + timedelta(minutes=5)) | changes
    token = jwt.encode(claims, settings.jwt_secret_key.get_secret_value(), algorithm="HS256")
    with pytest.raises(AuthenticationError):
        decode_access_token(token)


def test_rejects_incorrect_signature_and_malformed_token():
    token = jwt.encode(dict(sub="1", role="GESTIONNAIRE", exp=9999999999),
                       "a-different-test-key-of-at-least-32-bytes", algorithm="HS256")
    for value in (token, "not-a-token", ""):
        with pytest.raises(AuthenticationError):
            decode_access_token(value)


@pytest.mark.parametrize("changes", [
    {"is_active": False}, {"role": "unknown"},
    {"sender_client_id": None}, {"courier_id": 3},
    {"role": Role.GESTIONNAIRE},
    {"role": Role.LIVREUR, "sender_client_id": None, "courier_id": None},
])
def test_inactive_or_invalid_identity(changes):
    with pytest.raises(AuthenticationError):
        IdentityService(MagicMock()).require_active(user(**changes))


def test_token_identity_must_still_match_account():
    repository = MagicMock()
    repository.get.return_value = user(role=Role.GESTIONNAIRE, sender_client_id=None)
    token = create_access_token(to_current_user(user()))
    with pytest.raises(AuthenticationError):
        IdentityService(repository).authenticate_token(token)
    repository.get.return_value = None
    with pytest.raises(AuthenticationError):
        IdentityService(repository).authenticate_token(token)

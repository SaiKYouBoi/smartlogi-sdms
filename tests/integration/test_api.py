import pytest
from sqlalchemy import func, select

from app.modules.delivery_history.models import DeliveryHistory
from app.modules.delivery_history.repository import HistoryRepository
from app.modules.parcels.models import Parcel
from app.modules.recipients.models import Recipient
from tests.integration.conftest import PASSWORD, contact, create_parcel, login, parcel_request

pytestmark = pytest.mark.integration


def test_registration_login_and_rbac(client, manager):
    registration = contact("Sender@Example.com") | {"password": PASSWORD}
    response = client.post("/auth/register", json=registration)
    assert response.status_code == 201
    assert response.json()["role"] == "CLIENT_EXPEDITEUR"
    assert not {"password", "password_hash"} & response.json().keys()
    assert client.post("/auth/register", json=registration).status_code == 409
    assert client.post("/auth/register", json=registration | {"role": "GESTIONNAIRE"}).status_code == 422
    headers = login(client, "sender@example.com")
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["sender_client"]["email"] == "sender@example.com"
    for path in ("/auth/me", "/api/v1/parcels", "/health", "/api/v1/zones"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert client.get("/api/v1/parcels", headers=headers).status_code == 403
    assert client.get("/api/v1/me/parcels", headers=manager).status_code == 403
    assert client.get("/api/v1/zones", headers=headers).status_code == 403
    assert client.get("/api/v1/me/zones", headers=headers).status_code == 200
    assert client.post("/auth/login", json={"email": "sender@example.com", "password": "wrong"}).status_code == 401
    assert client.post("/auth/login", json={"email": "missing@example.com", "password": PASSWORD}).status_code == 401
    assert client.get("/docs").status_code == 401
    assert client.get("/docs", auth=("sender@example.com", PASSWORD)).status_code == 200
    assert client.get("/openapi.json", auth=("sender@example.com", PASSWORD)).status_code == 200











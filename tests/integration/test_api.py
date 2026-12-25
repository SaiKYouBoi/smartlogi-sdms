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


def test_lifecycle_ownership_and_public_tracking(client, setup):
    parcel = create_parcel(client, setup)
    other = create_parcel(client, setup, sender=1)
    path = f'/api/v1/parcels/{parcel["id"]}'
    sender_headers = setup["senders"][0][1]
    manager = setup["manager"]
    courier, courier_headers, _ = setup["couriers"][0]
    other_headers = setup["couriers"][1][1]
    assert client.get(path, headers=setup["senders"][1][1]).status_code == 404
    assert client.get(path, headers=courier_headers).status_code == 404
    assert client.patch(path + "/status", headers=sender_headers,
                        json={"expected_status": "created", "status": "collected"}).status_code == 403
    for index in range(2):
        mine = client.get("/api/v1/me/parcels", headers=setup["senders"][index][1]).json()
        assert [p["id"] for p in mine["items"]] == [parcel["id"] if index == 0 else other["id"]]
    assert client.put(path + "/assignment", headers=manager,
                      json={"courier_id": courier["id"]}).status_code == 200
    assert client.get(path, headers=other_headers).status_code == 404
    assert client.get("/api/v1/me/parcels", headers=other_headers).json()["total"] == 0
    assert client.get("/api/v1/me/parcels", headers=courier_headers).json()["total"] == 1
    assert client.patch(path + "/status", headers=other_headers,
                        json={"expected_status": "created", "status": "collected"}).status_code == 404
    assert client.patch(path + "/status", headers=courier_headers,
                        json={"expected_status": "created", "status": "delivered"}).status_code == 409
    previous = "created"
    for status in ("collected", "in stock", "in transit", "delivered"):
        change = {"expected_status": previous, "status": status, "comment": "Internal comment"}
        response = client.patch(path + "/status", headers=courier_headers, json=change)
        assert response.status_code == 200, response.text
        # Retrying a successful request is idempotent; no duplicate history entry.
        assert client.patch(path + "/status", headers=courier_headers, json=change).status_code == 200
        previous = status
    history = client.get(path + "/history", headers=manager).json()
    assert history["total"] == 5
    assert [entry["status"] for entry in history["items"]] == ["created", "collected", "in stock", "in transit", "delivered"]
    public = client.get(f'/public/colis/{parcel["id"]}/statut')
    assert public.status_code == 200
    assert set(public.json()) == {"status", "last_update_date", "destination_city"}
    assert public.json()["last_update_date"] == history["items"][-1]["change_date"]
    assert "Internal comment" not in public.text
    assert client.get(path + "/history", headers=sender_headers).status_code == 403
    assert client.patch(path, headers=manager, json={"description": "Correction"}).status_code == 409
    assert client.put(path + "/assignment", headers=manager,
                      json={"courier_id": setup["couriers"][1][0]["id"]}).status_code == 409


def test_filters_sorting_and_pagination(client, setup):
    first = create_parcel(client, setup)
    second = create_parcel(client, setup)
    create_parcel(client, setup, priority="low", destination_city="Rabat")
    params = dict(status="created", priority="high", zone_id=setup["zones"][0]["id"],
                  destination_city="casablanca", q="Books", sort_by="id", sort_order="desc", page_size=1)
    page = client.get("/api/v1/parcels", headers=setup["manager"], params=params).json()
    assert page["total"] == 2
    assert page["items"][0]["id"] == second["id"]
    page = client.get("/api/v1/parcels", headers=setup["manager"], params=params | {"page": 2}).json()
    assert page["items"][0]["id"] == first["id"]
    for params in ({"page": 0}, {"page_size": 101}, {"sort_by": "unknown"}, {"status": "lost"}):
        assert client.get("/api/v1/parcels", headers=setup["manager"], params=params).status_code == 422


def test_assignment_corrections_and_archive(client, setup, sessions):
    parcel = create_parcel(client, setup)
    path = f'/api/v1/parcels/{parcel["id"]}'
    manager = setup["manager"]
    courier = setup["couriers"][0][0]
    assert client.patch(path, headers=manager, json={"zone_id": setup["zones"][1]["id"]}).status_code == 200
    assert client.put(path + "/assignment", headers=manager, json={"courier_id": courier["id"]}).status_code == 409
    assert client.patch(path, headers=manager, json={"zone_id": courier["zone_id"]}).status_code == 200
    assert client.put(path + "/assignment", headers=manager, json={"courier_id": courier["id"]}).status_code == 200
    assert client.patch(path, headers=manager, json={"zone_id": setup["zones"][1]["id"]}).status_code == 409
    assert client.patch(f'/api/v1/couriers/{courier["id"]}', headers=manager,
                        json={"zone_id": setup["zones"][1]["id"]}).status_code == 409
    assert client.delete(path, headers=setup["senders"][0][1]).status_code == 403
    assert client.delete(path, headers=manager).status_code == 204
    assert client.get(path, headers=manager).status_code == 404
    assert client.get(f'/public/colis/{parcel["id"]}/statut').status_code == 404
    assert client.get("/api/v1/parcels", headers=manager).json()["total"] == 0
    assert client.get(path + "/history", headers=manager).json()["total"] == 1
    assert client.patch(path + "/status", headers=manager,
                        json={"expected_status": "created", "status": "collected"}).status_code == 404
    with sessions() as session:
        assert session.get(Parcel, parcel["id"]).deleted_at is not None
        assert session.scalar(select(func.count()).select_from(DeliveryHistory)) == 1


def test_inline_recipient_and_atomic_rollback(client, setup, sessions, monkeypatch):
    request = parcel_request(setup)
    request.pop("recipient_id")
    request["recipient"] = contact("new@example.com")
    headers = setup["senders"][0][1]
    result = client.post("/api/v1/parcels", headers=headers, json=request)
    assert result.status_code == 201, result.text
    assert result.json()["sender_client_id"] == setup["senders"][0][0]["sender_client_id"]
    assert client.post("/api/v1/parcels", headers=headers,
                       json=request | {"sender_client_id": setup["senders"][1][0]["sender_client_id"]}).status_code == 422
    with sessions() as session:
        counts = [session.scalar(select(func.count()).select_from(model))
                  for model in (Parcel, Recipient, DeliveryHistory)]

    def fail_history(*args, **kwargs):
        raise RuntimeError("Simulated history failure")

    monkeypatch.setattr(HistoryRepository, "append", fail_history)
    with pytest.raises(RuntimeError, match="Simulated history failure"):
        client.post("/api/v1/parcels", headers=headers, json=request)
    with sessions() as session:
        assert [session.scalar(select(func.count()).select_from(model))
                for model in (Parcel, Recipient, DeliveryHistory)] == counts
    path = f'/api/v1/parcels/{result.json()["id"]}/status'
    with pytest.raises(RuntimeError, match="Simulated history failure"):
        client.patch(path, headers=setup["manager"], json={"expected_status": "created", "status": "collected"})
    with sessions() as session:
        assert session.get(Parcel, result.json()["id"]).status == "created"


def test_courier_account_management(client, setup):
    manager = setup["manager"]
    courier, headers, account = setup["couriers"][0]
    path = f'/api/v1/courier-accounts/{account["id"]}'
    assert client.get(path, headers=manager).status_code == 200
    assert client.get("/api/v1/courier-accounts", headers=manager).json()["total"] == 2
    assert client.get(path, headers=headers).status_code == 403
    assert client.patch(path, headers=manager, json={"is_active": False}).status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.post("/auth/login", json={"email": account["email"], "password": PASSWORD}).status_code == 401
    assert client.patch(path, headers=manager, json={"is_active": True, "password": PASSWORD}).status_code == 200
    assert client.get("/auth/me", headers=login(client, account["email"])).json()["courier"]["id"] == courier["id"]
    assert client.post("/api/v1/courier-accounts", headers=manager, json={
        "email": "duplicate@example.com", "password": PASSWORD, "courier_id": courier["id"],
    }).status_code == 409
    assert client.delete(f'/api/v1/couriers/{courier["id"]}', headers=manager).status_code == 409

import os

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.dependencies import get_db
from app.main import create_app
from app.modules.auth.dependencies import get_identity_db
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import ManagerCreate
from app.modules.auth.service import AuthService

PASSWORD = "Integration-password-123"


@pytest.fixture(scope="session")
def database():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL *_test database.")
    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql" or not parsed.database.endswith("_test"):
        pytest.fail("Integration tests require a dedicated PostgreSQL database ending in _test.")
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(url, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture
def sessions(database):
    # Only the explicitly supplied *_test database is ever cleared.
    with database.begin() as connection:
        connection.execute(text(
            "TRUNCATE users, delivery_history, parcels, couriers, "
            "sender_clients, recipients, zones RESTART IDENTITY CASCADE"
        ))
    return sessionmaker(database, expire_on_commit=False)


@pytest.fixture
def client(sessions):
    app = create_app()

    def session_dependency():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = session_dependency
    app.dependency_overrides[get_identity_db] = session_dependency
    with TestClient(app) as http:
        yield http


def login(client, email):
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def contact(email):
    return dict(first_name="Test", last_name="Person", email=email,
                phone="0612345678", address="Casablanca")


@pytest.fixture
def manager(client, sessions):
    with sessions() as session:
        AuthService(UserRepository(session)).bootstrap_manager(
            ManagerCreate(email="manager@example.com", password=PASSWORD)
        )
    return login(client, "manager@example.com")


@pytest.fixture
def setup(client, manager):
    senders = []
    for index in range(2):
        email = f"sender{index}@example.com"
        response = client.post("/auth/register", json=contact(email) | {"password": PASSWORD})
        assert response.status_code == 201, response.text
        senders.append((response.json(), login(client, email)))
    zones, couriers = [], []
    for index in range(2):
        response = client.post("/api/v1/zones", headers=manager,
                               json={"name": f"Zone {index}", "postal_code": f"2000{index}"})
        assert response.status_code == 201, response.text
        zones.append(response.json())
        response = client.post("/api/v1/couriers", headers=manager, json={
            "first_name": "Courier", "last_name": str(index), "phone": "0611111111",
            "vehicle": "Van", "zone_id": zones[0]["id"],
        })
        assert response.status_code == 201, response.text
        courier = response.json()
        email = f"courier{index}@example.com"
        response = client.post("/api/v1/courier-accounts", headers=manager, json={
            "email": email, "password": PASSWORD, "courier_id": courier["id"],
        })
        assert response.status_code == 201, response.text
        couriers.append((courier, login(client, email), response.json()))
    response = client.post("/api/v1/recipients", headers=manager,
                           json=contact("recipient@example.com"))
    assert response.status_code == 201, response.text
    return dict(manager=manager, senders=senders, zones=zones,
                couriers=couriers, recipient=response.json())


def parcel_request(setup, **changes):
    return dict(description="Books", weight="2.500", destination_city="Casablanca",
                priority="high", recipient_id=setup["recipient"]["id"],
                zone_id=setup["zones"][0]["id"]) | changes


def create_parcel(client, setup, sender=0, **changes):
    response = client.post("/api/v1/parcels", headers=setup["senders"][sender][1],
                           json=parcel_request(setup, **changes))
    assert response.status_code == 201, response.text
    return response.json()

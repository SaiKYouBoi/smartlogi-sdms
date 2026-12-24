from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from app.core.actors import CurrentActor
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.couriers.models import Courier
from app.modules.delivery_history.models import DeliveryHistory
from app.modules.delivery_history.repository import TrackingSnapshot
from app.modules.delivery_history.schemas import HistoryListParams, StatusChange
from app.modules.delivery_history.service import HistoryService
from app.modules.parcels.models import Parcel
from app.modules.parcels.schemas import (
    ManagerParcelCreate, ParcelAssignment, ParcelCreate, ParcelListParams, ParcelUpdate,
)
from app.modules.parcels.service import ParcelService

NOW = datetime.now(timezone.utc)
MANAGER = CurrentActor(subject="1", role="manager")
SENDER = CurrentActor(subject="2", role="sender", sender_client_id=10)
COURIER = CurrentActor(subject="3", role="courier", courier_id=20)


def make_parcel(**changes):
    return Parcel(**(dict(
        id=1, description="Books", weight=Decimal("2.5"), priority="high",
        destination_city="Casablanca", status="created", creation_date=NOW,
        sender_client_id=10, recipient_id=30, zone_id=40, courier_id=20,
    ) | changes))


@pytest.fixture
def services():
    repository, couriers, history = MagicMock(), MagicMock(), MagicMock()
    parcel = make_parcel()
    repository.get.return_value = parcel
    repository.get_for_update.return_value = parcel
    repository.get_including_deleted.return_value = parcel
    couriers.get_for_update.return_value = Courier(id=20, zone_id=40)
    history.latest.return_value = DeliveryHistory(
        id=1, parcel_id=1, status="created", change_date=NOW, comment=None,
    )
    return ParcelService(repository, couriers, history), HistoryService(history, repository)


def request():
    return ParcelCreate(description="Books", weight="2.5", destination_city="Casablanca",
                        recipient_id=30, zone_id=40)


def test_atomic_creation_and_authenticated_owner(services):
    service, _ = services
    def add(parcel):
        parcel.id = 1
        return parcel
    service.repository.add.side_effect = add
    created = service.create(request(), SENDER)
    assert created.sender_client_id == 10
    assert created.status == "created"
    service.repository.session.begin.assert_called_once()
    service.history.append.assert_called_once_with(
        parcel_id=1, status="created", changed_at=created.creation_date,
    )
    service.history.append.side_effect = RuntimeError("history failed")
    with pytest.raises(RuntimeError):
        service.create(request(), SENDER)
    exit_call = service.repository.session.begin.return_value.__exit__.call_args
    assert exit_call.args[0] is RuntimeError  # Transaction exits with failure -> rollback.


def test_manager_creation_and_missing_references(services):
    service, _ = services
    service.repository.add.return_value = make_parcel()
    service.create_for_sender(ManagerParcelCreate(**request().model_dump(), sender_client_id=10), MANAGER)
    for method in ("has_sender", "has_recipient", "has_zone"):
        getattr(service.repository, method).return_value = False
        with pytest.raises(NotFoundError):
            service.create(request(), SENDER)
        getattr(service.repository, method).return_value = True
    with pytest.raises(ForbiddenError):
        service.create(request(), MANAGER)


@pytest.mark.parametrize("actor", [MANAGER, SENDER, COURIER])
def test_get_ownership(services, actor):
    service, _ = services
    assert service.get(1, actor).id == 1
    service.repository.get.return_value = make_parcel(sender_client_id=99, courier_id=99)
    if actor != MANAGER:
        with pytest.raises(NotFoundError):
            service.get(1, actor)
    service.repository.get.return_value = None
    with pytest.raises(NotFoundError):
        service.get(1, actor)


def test_list_scopes(services):
    service, _ = services
    service.repository.count.return_value = 1
    service.repository.list.return_value = [make_parcel()]
    params = ParcelListParams()
    assert service.list_all(params, MANAGER).total == 1
    assert service.repository.list.call_args.args[1] is None
    for actor, column in ((SENDER, "sender_client_id"), (COURIER, "courier_id")):
        assert service.list_mine(params, actor).items[0].id == 1
        assert column in str(service.repository.list.call_args.args[1])
    with pytest.raises(ForbiddenError):
        service.list_mine(params, MANAGER)
    with pytest.raises(ForbiddenError):
        service.list_all(params, SENDER)


def test_assignment_and_validation(services):
    service, _ = services
    data = ParcelAssignment(courier_id=20)
    service.repository.get_for_update.return_value.courier_id = None
    assert service.assign(1, data, MANAGER).courier_id == 20
    service.repository.flush.assert_called_once()
    service.assign(1, data, MANAGER)
    service.repository.flush.assert_called_once()  # Retry does not change anything.
    service.couriers.get_for_update.return_value.zone_id = 99
    with pytest.raises(ConflictError):
        service.assign(1, data, MANAGER)
    service.couriers.get_for_update.return_value = None
    with pytest.raises(NotFoundError):
        service.assign(1, data, MANAGER)


def test_update_and_archive(services):
    service, _ = services
    assert service.update(1, ParcelUpdate(description="Corrected"), MANAGER).description == "Corrected"
    with pytest.raises(ConflictError):
        service.update(1, ParcelUpdate(zone_id=99), MANAGER)
    service.repository.get_for_update.return_value.status = "collected"
    with pytest.raises(ConflictError):
        service.update(1, ParcelUpdate(weight="1"), MANAGER)
    service.delete(1, MANAGER)
    assert service.repository.get_for_update.return_value.deleted_at is not None
    with pytest.raises(ForbiddenError):
        service.delete(1, SENDER)


@pytest.mark.parametrize("old,new", [
    ("created", "collected"), ("collected", "in stock"),
    ("in stock", "in transit"), ("in transit", "delivered"),
])
def test_allowed_status_transitions(services, old, new):
    parcel_service, service = services
    parcel_service.repository.get_for_update.return_value.status = old
    service.history.latest.return_value.status = old
    response = service.change_status(1, StatusChange(expected_status=old, status=new, comment="Done"), COURIER)
    assert response.status == new
    assert service.history.append.call_args.kwargs["comment"] == "Done"
    assert service.history.append.call_args.kwargs["changed_at"] >= NOW
    service.change_status(1, StatusChange(expected_status=old, status=new), COURIER)
    service.history.append.assert_called_once()


@pytest.mark.parametrize("expected,status", [
    ("created", "delivered"), ("collected", "in stock"),
])
def test_forbidden_or_stale_transition(services, expected, status):
    _, service = services
    with pytest.raises(ConflictError):
        service.change_status(1, StatusChange(expected_status=expected, status=status), COURIER)
    service.history.append.assert_not_called()


def test_status_requires_ownership_and_consistent_history(services):
    _, service = services
    change = StatusChange(expected_status="created", status="collected")
    with pytest.raises(ForbiddenError):
        service.change_status(1, change, SENDER)
    service.parcels.get_for_update.return_value.courier_id = 99
    with pytest.raises(NotFoundError):
        service.change_status(1, change, COURIER)
    service.history.latest.return_value = None
    with pytest.raises(ConflictError):
        service.change_status(1, change, MANAGER)
    service.parcels.get_for_update.return_value = None
    with pytest.raises(NotFoundError):
        service.change_status(1, change, MANAGER)


def test_history_and_public_mapping(services):
    _, service = services
    service.history.count.return_value = 1
    service.history.list.return_value = [service.history.latest.return_value]
    assert service.list_history(1, HistoryListParams(), MANAGER).total == 1
    service.history.tracking_snapshot.return_value = TrackingSnapshot("created", "Casablanca", NOW)
    assert set(service.track(1).model_dump()) == {"status", "destination_city", "last_update_date"}
    service.history.tracking_snapshot.return_value = None
    with pytest.raises(NotFoundError):
        service.track(1)
    service.parcels.get_including_deleted.return_value = None
    with pytest.raises(NotFoundError):
        service.list_history(1, HistoryListParams(), MANAGER)

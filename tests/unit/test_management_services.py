from importlib import import_module
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ConflictError, NotFoundError


@pytest.mark.parametrize("module,prefix,values", [
    ("sender_clients", "SenderClient", dict(first_name="Amina", last_name="Test",
        email="amina@example.com", phone="0612345678", address="Casablanca")),
    ("recipients", "Recipient", dict(first_name="Amina", last_name="Test",
        email="amina@example.com", phone="0612345678", address="Casablanca")),
    ("zones", "Zone", dict(name="Centre", postal_code="20000")),
    ("couriers", "Courier", dict(first_name="Amina", last_name="Test",
        phone="0612345678", vehicle="Van", zone_id=1)),
])
def test_management_crud_mapping_and_conflicts(module, prefix, values):
    models = import_module(f"app.modules.{module}.models")
    schemas = import_module(f"app.modules.{module}.schemas")
    services = import_module(f"app.modules.{module}.service")
    repository, zones = MagicMock(), MagicMock()
    model = getattr(models, prefix)(id=1, **values)
    repository.get.return_value = model
    repository.get_for_update.return_value = model
    repository.add.return_value = model
    repository.count.return_value = 1
    repository.list.return_value = [model]
    repository.has_parcels.return_value = False
    repository.is_referenced.return_value = False
    service_type = getattr(services, prefix + "Service")
    service = service_type(repository, zones) if module == "couriers" else service_type(repository)
    suffix = "_zone" if module == "zones" else ""
    create = getattr(service, "create" + suffix)
    get = getattr(service, "get" + suffix)
    update = getattr(service, "update" + suffix)
    delete = getattr(service, "delete" + suffix)
    listing = getattr(service, "list_zones" if module == "zones" else "list")
    result = create(getattr(schemas, prefix + "Create")(**values))
    assert result.model_dump() == {"id": 1, **values}
    assert get(1).id == 1
    assert listing(getattr(schemas, prefix + "ListParams")()).total == 1
    field = "name" if module == "zones" else "first_name"
    assert getattr(update(1, getattr(schemas, prefix + "Update")(**{field: "Changed"})), field) == "Changed"
    if module == "couriers":
        assert update(1, schemas.CourierUpdate(zone_id=2)).zone_id == 2
        zones.get.return_value = None
        with pytest.raises(NotFoundError):
            create(schemas.CourierCreate(**values))
        zones.get.return_value = object()
        repository.has_parcels.return_value = True
        with pytest.raises(ConflictError):
            update(1, schemas.CourierUpdate(zone_id=3))
        repository.has_parcels.return_value = False
    delete(1)
    repository.delete.assert_called_once_with(model)
    repository.has_parcels.return_value = True
    repository.is_referenced.return_value = True
    with pytest.raises(ConflictError):
        delete(1)
    repository.get.return_value = None
    repository.get_for_update.return_value = None
    with pytest.raises(NotFoundError):
        get(1)
    with pytest.raises(NotFoundError):
        update(1, getattr(schemas, prefix + "Update")(**{field: "Missing"}))

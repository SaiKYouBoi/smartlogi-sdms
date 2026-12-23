"""Model checks using an isolated SQLite database and PostgreSQL DDL compilation.

SQLite IDs are explicit because production uses PostgreSQL BIGSERIAL IDs.
Run with: python -m pytest tests/unit/test_models.py
"""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import create_engine, event, insert, select, update
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, configure_mappers
from sqlalchemy.schema import CreateIndex, CreateTable

from app.core.database import Base
from app.modules import Courier, DeliveryHistory, Parcel, Recipient, SenderClient, Zone


class ModelTests(unittest.TestCase):
    def setUp(self):
        configure_mappers()
        self.engine = create_engine("sqlite://")

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        self.addCleanup(self.engine.dispose)
        contact = dict(
            first_name="Test", last_name="Contact", email="shared@example.com",
            phone="0600000000", address="Casablanca",
        )
        with Session(self.engine) as session, session.begin():
            session.add_all([
                Zone(id=1, name="Centre", postal_code="02000"),
                SenderClient(id=1, **contact),
                Recipient(id=1, **contact),
                Courier(
                    id=1, first_name="Test", last_name="Courier",
                    phone="0600000001", vehicle="Van", zone_id=1,
                ),
            ])

    def parcel_values(self, **overrides):
        return dict(
            id=1, description="Books", weight=Decimal("2.500"),
            destination_city="Casablanca", sender_client_id=1,
            recipient_id=1, zone_id=1,
        ) | overrides

    def create_parcel(self):
        with self.engine.begin() as connection:
            connection.execute(insert(Parcel).values(**self.parcel_values()))

    def test_postgresql_schema_compiles(self):
        self.assertEqual(len(Base.metadata.tables), 7)
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
            self.assertIn("BIGSERIAL", ddl)
            for index in table.indexes:
                self.assertTrue(str(CreateIndex(index).compile(dialect=postgresql.dialect())))
        for model, column in [(Parcel, "creation_date"), (DeliveryHistory, "change_date")]:
            self.assertTrue(model.__table__.c[column].type.timezone)

    def test_defaults_and_relationships(self):
        self.create_parcel()
        with Session(self.engine) as session, session.begin():
            parcel = session.get(Parcel, 1)
            self.assertEqual(parcel.status, "created")
            self.assertEqual(parcel.priority, "normal")
            self.assertEqual(parcel.weight, Decimal("2.500"))
            self.assertIsNotNone(parcel.creation_date)
            self.assertIsNone(parcel.courier)
            self.assertEqual(parcel.sender_client.parcels, [parcel])
            self.assertEqual(parcel.recipient.parcels, [parcel])
            self.assertEqual(parcel.zone.parcels, [parcel])
            parcel.courier = session.get(Courier, 1)
            session.flush()
            self.assertEqual(parcel.courier_id, 1)
            self.assertEqual(parcel.courier.parcels, [parcel])
            self.assertIs(parcel.courier.zone, parcel.zone)
            self.assertEqual(parcel.zone.postal_code, "02000")

    def test_invalid_parcel_values_are_rejected(self):
        for values in [
            {"weight": 0}, {"weight": -1}, {"status": "unknown"},
            {"priority": "urgent"}, {"sender_client_id": 999},
            {"recipient_id": 999}, {"zone_id": 999}, {"courier_id": 999},
            {"sender_client_id": None}, {"recipient_id": None}, {"zone_id": None},
        ]:
            with self.subTest(values=values), self.assertRaises(IntegrityError):
                with self.engine.begin() as connection:
                    connection.execute(insert(Parcel).values(**self.parcel_values(**values)))

    def test_documented_statuses_and_priorities_are_accepted(self):
        self.create_parcel()
        with self.engine.begin() as connection:
            for status in ["created", "collected", "in stock", "in transit", "delivered"]:
                connection.execute(update(Parcel).values(status=status))
            for priority in ["low", "normal", "high"]:
                connection.execute(update(Parcel).values(priority=priority))





if __name__ == "__main__":
    unittest.main()

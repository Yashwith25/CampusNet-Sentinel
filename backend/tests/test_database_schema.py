from datetime import datetime

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.models.base import Base
from app.models.device import Device
from app.models.ip_assignment import IPAssignment
from app.models.session import NetSession
from app.models.user import User


def test_metadata_contains_the_15_approved_tables():
    assert len(Base.metadata.tables) == 15
    assert set(Base.metadata.tables) == {
        "registration_requests", "registration_settings", "roster_entries",
        "users", "devices", "sessions", "ip_assignments", "usage_counters",
        "quota_events", "enforcement_actions", "flow_events",
        "domain_categories", "events", "notifications", "audit_logs",
    }


def test_sqlite_foreign_keys_are_enabled(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar_one() == 1


def test_relationships_and_delete_rules(db):
    inspector = inspect(db.get_bind())
    session_fks = {fk["constrained_columns"][0]: fk for fk in
                   inspector.get_foreign_keys("sessions")}
    assert session_fks["user_id"]["referred_table"] == "users"
    assert session_fks["user_id"]["options"]["ondelete"] == "CASCADE"
    assert session_fks["device_id"]["referred_table"] == "devices"
    assert session_fks["device_id"]["options"]["ondelete"] == "SET NULL"

    user = User(institutional_id="REL-1", name="Relation User", role="student")
    device = Device(user=user, device_identifier="dev-rel-1", device_name="Laptop",
                    device_type="laptop")
    session = NetSession(user=user, device=device, session_id="SES-REL-1",
                         started_at=datetime(2026, 1, 1), access_method="wifi")
    assignment = IPAssignment(session=session, ip_address="10.77.1.10",
                              address_family="IPv4")
    db.add_all([user, device, session, assignment])
    db.flush()

    assert user.devices == [device]
    assert user.sessions == [session]
    assert device.sessions == [session]
    assert session.ip_assignments == [assignment]


def test_unique_constraints_and_transaction_rollback(db):
    db.add(User(institutional_id="UNIQ-1", name="First", email="first@x",
                role="student"))
    db.flush()
    db.add(User(institutional_id="UNIQ-1", name="Second", email="second@x",
                role="student"))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()

    assert db.scalars(__import__("sqlalchemy").select(User)).all() == []

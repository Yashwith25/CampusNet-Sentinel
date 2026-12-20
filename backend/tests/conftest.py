from datetime import datetime
from pathlib import Path

import pytest
import yaml

from app.adapters.fake import FakeEmailSender, FakeGatewayAdapter
from app.core.audit import AuditLogger
from app.core.db import init_db, make_engine, make_session_factory
from app.core.safety import CircuitBreaker, KillSwitch
from app.models.user import User
from app.schemas.policy import NetworkPolicy
from app.services.accounting import AccountingService
from app.services.enforcement import EnforcementService
from app.services.notify import Notifier
from app.services.quota import QuotaService

ROOT = Path(__file__).resolve().parents[2]
POLICY_FILE = ROOT / "policies" / "student-network.yaml"
ENV_FILE = ROOT / "environments" / "campusnet-isolated-lab.yaml"
TEST_FILE = ROOT / "tests" / "student-restricted-ipv4.yaml"
ALLOW_TEST_FILE = ROOT / "tests" / "student-academic-allow.yaml"

T0 = datetime(2026, 12, 2, 10, 0, 0)    # naive UTC


def policy_dict() -> dict:
    return yaml.safe_load(POLICY_FILE.read_text())


def make_policy(limit_value=1, unit="MiB", **overrides) -> NetworkPolicy:
    d = policy_dict()
    d["usage_quota"]["limit"] = {"value": limit_value, "unit": unit}
    for k, v in overrides.items():
        d[k] = v
    return NetworkPolicy.model_validate(d)


@pytest.fixture
def db():
    engine = make_engine("sqlite://")
    init_db(engine)
    session = make_session_factory(engine)()
    yield session
    session.close()


@pytest.fixture
def student(db):
    u = User(institutional_id="STU-1042", name="Lab Student", email="stu1042@lab.local", role="student")
    db.add(u)
    db.flush()
    return u


@pytest.fixture
def admin_user(db):
    u = User(institutional_id="ADM-1", name="Lab Admin", email="adm@lab.local", role="it_admin")
    db.add(u)
    db.flush()
    return u


@pytest.fixture
def stack(db):
    """A fully wired set of services using fakes (1 MiB monthly quota)."""
    class S: ...
    s = S()
    s.db = db
    s.policy = make_policy()
    s.gateway = FakeGatewayAdapter()
    s.mail = FakeEmailSender()
    s.audit = AuditLogger(db)
    s.kill = KillSwitch()
    s.breaker = CircuitBreaker(max_actions=20, window_seconds=60, failure_threshold=3)
    s.accounting = AccountingService(db)
    s.quota = QuotaService(db, s.policy, s.accounting, s.audit)
    s.enforcer = EnforcementService(db, s.gateway, s.audit, s.policy, s.kill, s.breaker, clock=lambda: T0)
    s.notifier = Notifier(db, s.mail, clock=lambda: T0)
    return s

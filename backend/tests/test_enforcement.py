import json
from datetime import timedelta

import pytest

from app.adapters.base import ActionType, Capability
from app.adapters.fake import FakeGatewayAdapter
from app.models.enforcement import EnforcementAction
from conftest import T0


@pytest.fixture
def live(stack, student):
    stack.accounting.start_session(student.id, "SES-1", "10.77.1.5", T0)
    return stack


def test_throttle_applied_and_verified_by_measurement(live, student):
    row = live.enforcer.throttle(student, 1.0, "manual test", "admin1")
    assert row.status == "verified"
    assert live.gateway.state["SES-1"] == {"throttle": 1.0}
    assert "measured 1.00 Mbps" in row.verify_detail


def test_ineffective_gateway_is_unverified_not_verified(live, student):
    live.gateway.ineffective = True            # API says OK but nothing changed
    row = live.enforcer.throttle(student, 1.0, "manual test", "admin1")
    assert row.status == "unverified"          # the key claim: status label != proof


def test_gateway_rejection_recorded_as_failed(live, student):
    live.gateway.fail_apply = True
    assert live.enforcer.throttle(student, 1.0, "x", "admin1").status == "failed"


def test_gateway_exception_recorded_as_failed(live, student):
    live.gateway.raise_on_apply = True
    row = live.enforcer.throttle(student, 1.0, "x", "admin1")
    assert row.status == "failed" and "unreachable" in row.verify_detail


def test_unsupported_capability(stack, student):
    stack.gateway = FakeGatewayAdapter(capabilities={Capability.RESTORE_SESSION})
    stack.enforcer.adapter = stack.gateway
    stack.accounting.start_session(student.id, "SES-1", None, T0)
    row = stack.enforcer.throttle(student, 1.0, "x", "admin1")
    assert row.status == "unsupported" and stack.gateway.state == {}


def test_no_active_session(stack, student):
    assert stack.enforcer.throttle(student, 1.0, "x", "admin1").status == "failed"


def test_restore_after_throttle_is_verified(live, student):
    live.enforcer.throttle(student, 1.0, "quota", "admin1")
    row = live.enforcer.restore(student, "approved extension", "admin1")
    assert row.status == "verified" and "SES-1" not in live.gateway.state


def test_suspend_then_restore(live, student):
    assert live.enforcer.suspend(student, "abuse", "admin1").status == "verified"
    assert live.gateway.measure_mbps("SES-1") == 0.0
    assert live.enforcer.restore(student, "reviewed", "admin1").status == "verified"


def test_manual_action_requires_reason(live, student):
    row = live.enforcer.throttle(student, 1.0, "   ", "admin1")
    assert row.status == "refused" and row.verify_detail == "reason_required"
    assert live.gateway.state == {}


def test_protected_role_never_auto_restricted(stack, admin_user):
    stack.accounting.start_session(admin_user.id, "SES-A", None, T0)
    row = stack.enforcer.handle_quota_exceeded(admin_user)
    assert row.status == "refused" and row.verify_detail == "protected_role"
    assert stack.gateway.state == {}


def test_kill_switch_stops_automation_but_not_manual_restore(live, student):
    live.enforcer.throttle(student, 1.0, "x", "admin1")
    live.kill.activate()
    assert live.enforcer.handle_quota_exceeded(student).status == "refused"
    assert live.enforcer.restore(student, "kill switch cleanup", "admin1").status == "verified"


def test_circuit_breaker_blocks_mass_enforcement(stack, db):
    from app.models.user import User
    stack.breaker.max_actions = 3
    refused = 0
    for i in range(6):
        u = User(institutional_id=f"S-{i}", name="s", role="student", email=f"s{i}@x")
        db.add(u)
        db.flush()
        stack.accounting.start_session(u.id, f"SES-{i}", None, T0)
        row = stack.enforcer.handle_quota_exceeded(u)
        refused += row.status == "refused"
    assert refused == 3 and len(stack.gateway.state) == 3
    assert stack.breaker.is_open


def test_repeated_verification_failures_open_breaker(live, student):
    live.gateway.ineffective = True
    for _ in range(3):
        live.enforcer.throttle(student, 1.0, "x", "admin1")
    assert live.breaker.is_open


def test_throttle_is_idempotent(live, student):
    live.enforcer.throttle(student, 1.0, "x", "admin1")
    live.enforcer.throttle(student, 1.0, "x again", "admin1")
    assert live.gateway.state["SES-1"] == {"throttle": 1.0}


def test_every_action_is_audited_and_chain_valid(live, student):
    live.enforcer.throttle(student, 1.0, "x", "admin1")
    live.enforcer.restore(student, "y", "admin1")
    assert live.audit.verify_chain().ok
    from sqlalchemy import select
    from app.models.audit_log import AuditLog
    actions = [a.action for a in live.db.scalars(select(AuditLog))]
    assert actions.count("enforcement.requested") == 2 and actions.count("enforcement.verified") == 2


def test_review_mode_takes_no_network_action(live, student):
    from app.schemas.policy import NetworkPolicy
    d = live.policy.model_dump(mode="json")
    d["enforcement"]["quota_exceeded"] = {"action": "require_review"}
    live.enforcer.policy = NetworkPolicy.model_validate(d)
    assert live.enforcer.handle_quota_exceeded(student) is None
    assert live.gateway.state == {}

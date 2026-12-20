"""The Month-3 vertical slice, using fakes for the gateway and mail server:
login -> usage -> 80/95/100% -> throttle (verified) -> email -> admin restore -> audit intact."""
from datetime import timedelta

from sqlalchemy import select

from app.models.enforcement import EnforcementAction
from app.models.quota import QuotaEvent
from conftest import T0

MIB = 1024 * 1024
STAFF = ["lecturer@lab.local", "itadmin@lab.local"]


def test_full_slice(stack, student):
    s = stack
    s.accounting.start_session(student.id, "SES-7821", "10.77.1.5", T0)

    # 70%: silence
    s.accounting.record_update("SES-7821", 10_000, int(0.7 * MIB), T0 + timedelta(minutes=1))
    s.quota.process(student, T0, s.notifier, s.enforcer, STAFF)
    assert s.mail.outbox == []

    # 85%: student warned
    s.accounting.record_update("SES-7821", 10_000, int(0.85 * MIB), T0 + timedelta(minutes=2))
    s.quota.process(student, T0, s.notifier, s.enforcer, STAFF)
    assert [r for r, _, _ in s.mail.outbox] == ["stu1042@lab.local"]

    # 96%: student + staff
    s.accounting.record_update("SES-7821", 10_000, int(0.96 * MIB), T0 + timedelta(minutes=3))
    s.quota.process(student, T0, s.notifier, s.enforcer, STAFF)
    assert len(s.mail.outbox) == 4

    # 102%: throttle applied and VERIFIED, then student + staff notified
    s.accounting.record_update("SES-7821", 10_000, int(1.02 * MIB), T0 + timedelta(minutes=4))
    s.quota.process(student, T0, s.notifier, s.enforcer, STAFF)
    action = s.db.scalars(select(EnforcementAction)).one()
    assert (action.action, action.status, action.automated) == ("throttle", "verified", True)
    assert s.gateway.measure_mbps("SES-7821") == 1.0
    final = s.mail.outbox[-1]
    assert "quota exceeded" in final[1] and "Speed limited to 1.0 Mbps" in final[2]
    assert "Status: verified" in final[2]

    # Re-running changes nothing: thresholds are one-shot, emails are not duplicated
    before = len(s.mail.outbox)
    s.quota.process(student, T0, s.notifier, s.enforcer, STAFF)
    assert len(s.mail.outbox) == before
    assert len(s.db.scalars(select(QuotaEvent)).all()) == 4 - 1  # 80, 95, 100

    # Admin approves an extension and restores access (verified)
    row = s.enforcer.restore(student, "quota extension approved", "admin1")
    assert row.status == "verified" and s.gateway.measure_mbps("SES-7821") == 100.0

    # Everything is in the tamper-evident log
    report = s.audit.verify_chain()
    assert report.ok and report.checked == 7   # 3 thresholds + 2 throttle + 2 restore entries

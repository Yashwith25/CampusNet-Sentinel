from datetime import datetime, timedelta

from sqlalchemy import select

from app.models.quota import QuotaEvent
from app.schemas.policy import ThresholdAction as TA
from conftest import T0

MIB = 1024 * 1024


def feed(stack, user, total_bytes, at=T0, sid="SES-1"):
    stack.accounting.start_session(user.id, sid, "10.77.1.5", T0 - timedelta(hours=1))
    stack.accounting.record_update(sid, 0, total_bytes, at)


def test_below_first_threshold_nothing_fires(stack, student):
    feed(stack, student, int(0.79 * MIB))
    assert stack.quota.evaluate(student.id, T0) == []


def test_exact_boundary_fires_80(stack, student):
    limit = 1 * MIB
    feed(stack, student, limit * 80 // 100 + 1)          # 1 MiB*0.8 is not an integer; +1 crosses
    fired = stack.quota.evaluate(student.id, T0)
    assert [f.percent for f in fired] == [80]


def test_one_byte_short_does_not_fire(stack, student):
    feed(stack, student, (1 * MIB * 80) // 100 - 1)
    assert stack.quota.evaluate(student.id, T0) == []


def test_each_threshold_fires_once_in_order(stack, student):
    stack.accounting.start_session(student.id, "SES-1", None, T0 - timedelta(hours=1))
    seen = []
    for i, frac in enumerate([0.5, 0.81, 0.82, 0.96, 1.0, 1.2]):
        stack.accounting.record_update("SES-1", 0, int(frac * MIB), T0 + timedelta(seconds=i))
        seen += [f.percent for f in stack.quota.evaluate(student.id, T0 + timedelta(seconds=i))]
    assert seen == [80, 95, 100]


def test_repeat_evaluation_does_not_refire(stack, student):
    feed(stack, student, 2 * MIB)
    assert len(stack.quota.evaluate(student.id, T0)) == 3
    assert stack.quota.evaluate(student.id, T0) == []
    assert len(stack.db.scalars(select(QuotaEvent)).all()) == 3


def test_new_period_fires_again(stack, student):
    feed(stack, student, 2 * MIB)
    stack.quota.evaluate(student.id, T0)
    next_month = datetime(2027, 1, 5, 10, 0)
    stack.accounting.record_update("SES-1", 0, 4 * MIB, next_month)
    # only the 2 MiB delta in January counts: 200% of 1 MiB again
    fired = stack.quota.evaluate(student.id, next_month)
    assert [f.percent for f in fired] == [80, 95, 100]
    assert {f.period_key for f in fired} == {"2027-01"}


def test_disabled_quota_never_fires(stack, student):
    from conftest import make_policy
    from app.services.quota import QuotaService
    d = stack.policy.model_dump(mode="json")
    d["usage_quota"]["enabled"] = False
    from app.schemas.policy import NetworkPolicy
    svc = QuotaService(stack.db, NetworkPolicy.model_validate(d), stack.accounting)
    feed(stack, student, 5 * MIB)
    assert svc.evaluate(student.id, T0) == []


def test_jump_records_all_but_acts_on_highest(stack, student):
    feed(stack, student, int(1.1 * MIB))
    fired = stack.quota.process(student, T0, stack.notifier, stack.enforcer, ["staff@lab.local"])
    assert [f.percent for f in fired] == [80, 95, 100]
    assert fired[-1].action is TA.APPLY_QUOTA_ENFORCEMENT
    subjects = {s for _, s, _ in stack.mail.outbox}
    assert subjects == {"CampusNet Sentinel: quota exceeded"}      # no 80%/95% spam


def test_warning_80_notifies_student_only(stack, student):
    feed(stack, student, int(0.85 * MIB))
    stack.quota.process(student, T0, stack.notifier, stack.enforcer, ["staff@lab.local"])
    assert [r for r, _, _ in stack.mail.outbox] == ["stu1042@lab.local"]
    assert stack.gateway.state == {}                                # nothing enforced


def test_95_notifies_student_and_staff(stack, student):
    feed(stack, student, int(0.96 * MIB))
    stack.quota.process(student, T0, stack.notifier, stack.enforcer, ["staff@lab.local"])
    assert sorted(r for r, _, _ in stack.mail.outbox) == ["staff@lab.local", "stu1042@lab.local"]


def test_usage_exactly_at_threshold_fires_but_one_byte_less_does_not(stack, student):
    """5 MiB limit -> 80% is exactly 4 MiB (an integer), so the boundary is testable."""
    from conftest import make_policy
    from app.services.quota import QuotaService
    svc = QuotaService(stack.db, make_policy(limit_value=5), stack.accounting)
    stack.accounting.start_session(student.id, "SES-B", None, T0 - timedelta(hours=1))
    at80 = 4 * MIB
    stack.accounting.record_update("SES-B", 0, at80 - 1, T0)
    assert svc.evaluate(student.id, T0) == []                       # one byte short
    stack.accounting.record_update("SES-B", 0, at80, T0 + timedelta(seconds=1))
    assert [f.percent for f in svc.evaluate(student.id, T0)] == [80]  # exactly at 80%
    stack.accounting.record_update("SES-B", 0, 5 * MIB, T0 + timedelta(seconds=2))
    assert [f.percent for f in svc.evaluate(student.id, T0)] == [95, 100]   # exactly 100% fires

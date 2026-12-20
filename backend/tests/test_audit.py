from sqlalchemy import delete, text

from app.core.audit import AuditLogger
from app.models.audit_log import AuditLog


def seed(db, n=5):
    a = AuditLogger(db)
    for i in range(n):
        a.append("admin", "policy.change", {"i": i})
    return a


def test_empty_chain_is_ok(db):
    assert AuditLogger(db).verify_chain().ok


def test_intact_chain_verifies(db):
    r = seed(db).verify_chain()
    assert r.ok and r.checked == 5


def test_modified_entry_detected(db):
    a = seed(db)
    db.execute(text("UPDATE audit_logs SET detail=:d WHERE id=3"), {"d": '{"i":99}'})
    r = a.verify_chain()
    assert not r.ok and r.first_bad_id == 3


def test_deleted_entry_detected(db):
    a = seed(db)
    db.execute(delete(AuditLog).where(AuditLog.id == 3))
    r = a.verify_chain()
    assert not r.ok and r.first_bad_id == 4


def test_actor_change_detected(db):
    a = seed(db)
    db.execute(text("UPDATE audit_logs SET actor='someone_else' WHERE id=2"))
    assert not a.verify_chain().ok

from sqlalchemy import select

from app.adapters.email_smtp import SmtpEmailSender
from app.adapters.fake import FakeEmailSender
from app.models.notification import Notification
from app.services.notify import Notifier, human_bytes

VARS = {"account": "STU-1042", "period": "2026-12", "percent": 80,
        "usage": "0.8 MiB", "limit": "1.0 MiB"}


def test_send_records_status(db):
    n = Notifier(db, FakeEmailSender()).send("a@x.local", "quota_warning", VARS, "k1")
    assert n.status == "sent" and n.attempts == 1 and n.sent_at


def test_template_fills_variables_and_states_only_observations(db):
    mail = FakeEmailSender()
    Notifier(db, mail).send("a@x.local", "quota_warning", VARS)
    _, subject, body = mail.outbox[0]
    assert "80%" in subject and "STU-1042" in body
    assert "download" not in body.lower() or "downloaded" not in body.lower()


def test_dedup_suppresses_second_send(db):
    mail = FakeEmailSender()
    nt = Notifier(db, mail)
    a = nt.send("a@x.local", "quota_warning", VARS, "same")
    b = nt.send("a@x.local", "quota_warning", VARS, "same")
    assert a.id == b.id and len(mail.outbox) == 1


def test_different_recipients_not_deduplicated(db):
    mail = FakeEmailSender()
    nt = Notifier(db, mail)
    nt.send("a@x.local", "quota_warning", VARS, "same")
    nt.send("b@x.local", "quota_warning", VARS, "same")
    assert len(mail.outbox) == 2


def test_failure_then_retry_succeeds(db):
    mail = FakeEmailSender(fail_times=1)
    nt = Notifier(db, mail)
    n = nt.send("a@x.local", "quota_warning", VARS, "k")
    assert n.status == "failed" and "smtp" in n.last_error
    assert nt.retry_failed() == 1
    assert n.status == "sent" and n.attempts == 2


def test_gives_up_after_max_attempts(db):
    mail = FakeEmailSender(fail_times=99)
    nt = Notifier(db, mail, max_attempts=3)
    n = nt.send("a@x.local", "quota_warning", VARS, "k")
    nt.retry_failed()
    nt.retry_failed()
    assert n.status == "dead" and n.attempts == 3
    assert nt.retry_failed() == 0                       # nothing left to retry


def test_dead_notification_can_be_resent_under_same_key(db):
    mail = FakeEmailSender(fail_times=3)
    nt = Notifier(db, mail, max_attempts=3)
    nt.send("a@x.local", "quota_warning", VARS, "k")
    nt.retry_failed(); nt.retry_failed()
    again = nt.send("a@x.local", "quota_warning", VARS, "k")
    assert again.status == "sent"


def test_human_bytes():
    assert human_bytes(0) == "0 B"
    assert human_bytes(1536) == "1.5 KiB"
    assert human_bytes(30 * 1024**3) == "30.0 GiB"


def test_smtp_message_building():
    s = SmtpEmailSender("localhost", 1025, "campusnet@lab.local")
    m = s.build_message("a@x.local", "Subj", "Body")
    assert m["To"] == "a@x.local" and m["From"] == "campusnet@lab.local" and m["Subject"] == "Subj"
    assert "Body" in m.get_content()


def test_smtp_send_uses_smtp_client(monkeypatch):
    calls = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout): calls["conn"] = (host, port)
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): calls["tls"] = True
        def login(self, u, p): calls["login"] = (u, p)
        def send_message(self, msg): calls["sent"] = msg["To"]

    monkeypatch.setattr("app.adapters.email_smtp.smtplib.SMTP", FakeSMTP)
    SmtpEmailSender("mail.lab", 587, "c@lab", "u", "p", use_starttls=True).send("a@x", "s", "b")
    assert calls == {"conn": ("mail.lab", 587), "tls": True, "login": ("u", "p"), "sent": "a@x"}

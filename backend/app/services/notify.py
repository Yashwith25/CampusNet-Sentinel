"""Notifications: render admin-defined templates, send, record status, retry, deduplicate.

Messages state only what was observed. They never claim a specific file was
downloaded and carry the account ID, not personal details."""
from string import Template
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.notification import Notification

TEMPLATES: dict[str, tuple[str, str]] = {
    "quota_warning": (
        "CampusNet Sentinel: quota warning ($percent% used)",
        "Account: $account\nPeriod: $period\nUsage: $usage of $limit ($percent%)\n\n"
        "No action has been taken. Review your usage in the secured dashboard."),
    "quota_exceeded": (
        "CampusNet Sentinel: quota exceeded",
        "Account: $account\nPeriod: $period\nConfigured limit: $limit\nMeasured usage: $usage\n"
        "Action: $action_summary\n\n"
        "Review the supporting records and restore access through the secured administrator dashboard."),
}


class EmailSender(Protocol):
    def send(self, recipient: str, subject: str, body: str) -> None: ...


def human_bytes(n: int) -> str:
    size = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{n} B"


class Notifier:
    def __init__(self, db: Session, sender: EmailSender, max_attempts: int = 3,
                 templates: dict | None = None, clock=utcnow):
        self.db, self.sender, self.max_attempts, self.clock = db, sender, max_attempts, clock
        self.templates = templates or TEMPLATES

    def send(self, recipient: str, template: str, variables: dict,
             dedup_key: str | None = None) -> Notification:
        if dedup_key:
            existing = self.db.scalars(
                select(Notification).where(Notification.recipient == recipient,
                                           Notification.dedup_key == dedup_key,
                                           Notification.status != "dead")).first()
            if existing:
                return existing
        subj_t, body_t = self.templates[template]
        note = Notification(recipient=recipient, template=template,
                            subject=Template(subj_t).safe_substitute(variables),
                            body=Template(body_t).safe_substitute(variables),
                            dedup_key=dedup_key, created_at=self.clock())
        self.db.add(note)
        self.db.flush()
        self._attempt(note)
        return note

    def _attempt(self, note: Notification) -> None:
        note.attempts += 1
        try:
            self.sender.send(note.recipient, note.subject, note.body)
        except Exception as e:  # noqa: BLE001 - any delivery failure is recorded
            note.last_error = str(e)
            note.status = "dead" if note.attempts >= self.max_attempts else "failed"
        else:
            note.status, note.sent_at, note.last_error = "sent", self.clock(), None
        self.db.flush()

    def retry_failed(self) -> int:
        """Retry notifications still within their attempt budget. Returns how many were retried."""
        pending = self.db.scalars(
            select(Notification).where(Notification.status == "failed")).all()
        for n in pending:
            self._attempt(n)
        return len(pending)

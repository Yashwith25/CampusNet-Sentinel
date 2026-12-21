"""Tamper-evident audit log using SHA-256 hash chaining."""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.base import utcnow

GENESIS = "0" * 64


def _digest(prev: str, ts: datetime, actor: str, action: str, detail: str) -> str:
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    else:
        ts = ts.astimezone(timezone.utc)
    payload = json.dumps(
        {"prev": prev, "ts": ts.isoformat(), "actor": actor, "action": action, "detail": detail},
        sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


@dataclass(frozen=True)
class ChainReport:
    ok: bool
    checked: int
    first_bad_id: int | None = None
    problem: str = ""


class AuditLogger:
    def __init__(self, db: Session):
        self.db = db

    def append(self, actor: str, action: str, detail: dict | None = None,
               ts: datetime | None = None) -> AuditLog:
        last = self.db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).first()
        prev = last.hash if last else GENESIS
        ts = ts or utcnow()
        detail_json = json.dumps(detail or {}, sort_keys=True, separators=(",", ":"), default=str)
        entry = AuditLog(ts=ts, actor=actor, action=action, detail=detail_json,
                         prev_hash=prev, hash=_digest(prev, ts, actor, action, detail_json))
        self.db.add(entry)
        self.db.flush()
        return entry

    def verify_chain(self) -> ChainReport:
        rows = self.db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
        prev = GENESIS
        for row in rows:
            if row.prev_hash != prev:
                return ChainReport(False, len(rows), row.id, "broken link (entry removed or reordered)")
            if row.hash != _digest(row.prev_hash, row.ts, row.actor, row.action, row.detail):
                return ChainReport(False, len(rows), row.id, "entry content modified")
            prev = row.hash
        return ChainReport(True, len(rows))

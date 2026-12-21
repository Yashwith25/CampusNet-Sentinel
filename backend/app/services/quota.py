"""Deterministic quota thresholds. No AI: exact byte arithmetic only.

Each threshold fires at most once per user per period (enforced by a unique
database constraint). If several thresholds are crossed in one evaluation, all
are recorded but only the HIGHEST is acted on, to avoid notification spam."""
import json
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import AuditLogger
from app.models.quota import QuotaEvent
from app.models.user import User
from app.schemas.policy import NetworkPolicy, ThresholdAction
from app.services.accounting import AccountingService, period_bounds
from app.services.notify import Notifier, human_bytes


@dataclass(frozen=True)
class FiredThreshold:
    user_id: int
    percent: int
    action: ThresholdAction
    usage_bytes: int
    limit_bytes: int
    period_key: str


class QuotaService:
    def __init__(self, db: Session, policy: NetworkPolicy, accounting: AccountingService,
                 audit: AuditLogger | None = None):
        self.db, self.policy, self.accounting, self.audit = db, policy, accounting, audit

    def current_usage(self, user_id: int, now: datetime) -> tuple[int, int, str]:
        q = self.policy.usage_quota
        start, end, key = period_bounds(now, q.period.value, q.timezone)
        used = self.accounting.usage_total(user_id, start, end, q.count_upload, q.count_download)
        return used, q.limit.to_bytes(), key

    def evaluate(self, user_id: int, now: datetime) -> list[FiredThreshold]:
        q = self.policy.usage_quota
        if not (self.policy.metadata.enabled and q.enabled):
            return []
        used, limit, key = self.current_usage(user_id, now)
        fired: list[FiredThreshold] = []
        for t in q.warning_thresholds:
            if used * 100 < limit * t.percent:          # exact integer comparison
                continue
            already = self.db.scalars(select(QuotaEvent).where(
                QuotaEvent.user_id == user_id, QuotaEvent.period_key == key,
                QuotaEvent.threshold_percent == t.percent)).first()
            if already:
                continue
            try:
                with self.db.begin_nested():
                    self.db.add(QuotaEvent(
                        user_id=user_id, period_key=key,
                        threshold_percent=t.percent, usage_bytes=used,
                        quota_limit_bytes=limit, event_type="threshold",
                        fired_at=now))
            except IntegrityError:      # a concurrent worker fired it first
                continue
            if self.audit:
                self.audit.append("system", "quota.threshold_fired",
                                  {"user_id": user_id, "percent": t.percent, "usage_bytes": used,
                                   "limit_bytes": limit, "period": key})
            fired.append(FiredThreshold(user_id, t.percent, t.action, used, limit, key))
        return fired

    def process(self, user: User, now: datetime, notifier: Notifier, enforcer,
                staff_recipients: list[str]) -> list[FiredThreshold]:
        fired = self.evaluate(user.id, now)
        if not fired:
            return fired
        top = fired[-1]
        variables = {"account": user.institutional_id, "period": top.period_key,
                     "percent": top.percent, "usage": human_bytes(top.usage_bytes),
                     "limit": human_bytes(top.limit_bytes)}
        key = f"quota:{user.id}:{top.period_key}:{top.percent}"
        recipients = [user.email] if user.email else []

        if top.action is ThresholdAction.NOTIFY_STUDENT:
            template = "quota_warning"
        elif top.action is ThresholdAction.NOTIFY_STUDENT_AND_STAFF:
            template, recipients = "quota_warning", recipients + staff_recipients
        else:
            row = enforcer.handle_quota_exceeded(user)
            variables["action_summary"] = self._summary(row)
            template, recipients = "quota_exceeded", recipients + staff_recipients

        for r in recipients:
            notifier.send(r, template, variables, dedup_key=key)
        return fired

    @staticmethod
    def _summary(row) -> str:
        if row is None:
            return "No network action taken; flagged for administrator review."
        if row.action == "throttle":
            mbps = json.loads(row.params).get("speed_limit_mbps")
            what = f"Speed limited to {mbps} Mbps"
        else:
            what = "Session suspended"
        return f"{what}. Status: {row.status}."

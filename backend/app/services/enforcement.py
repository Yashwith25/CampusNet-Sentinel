"""Turn a decision into a VERIFIED network change.

Every call leaves an enforcement_actions row and audit entries. Statuses:
  refused      a safety rule blocked it (protected role, kill switch, breaker, no reason)
  unsupported  the gateway lacks the capability
  failed       gateway rejected or was unreachable
  unverified   gateway accepted, but independent verification did not confirm it
  verified     applied AND confirmed (e.g. measured throughput)
"""
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import (REQUIRED_CAPABILITY, ActionRequest, ActionType, ApplyResult,
                               GatewayAdapter, Target, VerifyResult)
from app.core.audit import AuditLogger
from app.core.safety import CircuitBreaker, KillSwitch, is_protected
from app.models.base import utcnow
from app.models.enforcement import EnforcementAction
from app.models.session import NetSession
from app.models.user import User
from app.schemas.policy import NetworkPolicy, QuotaAction


class EnforcementService:
    def __init__(self, db: Session, adapter: GatewayAdapter, audit: AuditLogger,
                 policy: NetworkPolicy, kill_switch: KillSwitch, breaker: CircuitBreaker,
                 clock=utcnow):
        self.db, self.adapter, self.audit = db, adapter, audit
        self.policy, self.kill_switch, self.breaker, self.clock = policy, kill_switch, breaker, clock

    # ---- helpers -------------------------------------------------------
    def _active_session(self, user_id: int) -> NetSession | None:
        return self.db.scalars(
            select(NetSession).where(NetSession.user_id == user_id, NetSession.status == "active")
            .order_by(NetSession.started_at.desc()).limit(1)).first()

    def _refusal(self, user: User, automated: bool, restrictive: bool,
                 reason: str, now: datetime) -> str | None:
        if automated and restrictive:
            if self.kill_switch.is_active():
                return "kill_switch_active"
            if is_protected(user.role, self.policy.automation_safety.protected_roles):
                return "protected_role"
            if (self.policy.automation_safety.circuit_breaker_enabled
                    and not self.breaker.allow(now)):
                return f"circuit_breaker_open: {self.breaker.reason}"
        if (not automated and self.policy.enforcement.require_reason_for_override
                and not reason.strip()):
            return "reason_required"
        return None

    def _finish(self, row: EnforcementAction, status: str, detail: str, initiator: str) -> EnforcementAction:
        row.status, row.verify_detail = status, detail
        self.audit.append(initiator, f"enforcement.{status}",
                          {"action_id": row.id, "user_id": row.user_id, "action": row.action,
                           "session": row.session_id, "detail": detail})
        self.db.flush()
        return row

    # ---- core ----------------------------------------------------------
    def apply(self, user: User, action: ActionType, reason: str, initiator: str,
              automated: bool, speed_limit_mbps: float | None = None) -> EnforcementAction:
        now = self.clock()
        session = self._active_session(user.id)
        row = EnforcementAction(
            user_id=user.id, session_id=session.session_id if session else None,
            action=action.value, params=json.dumps({"speed_limit_mbps": speed_limit_mbps}),
            reason=reason, initiator=initiator, automated=automated, requested_at=now)
        self.db.add(row)
        self.db.flush()
        self.audit.append(initiator, "enforcement.requested",
                          {"action_id": row.id, "user_id": user.id, "action": action.value,
                           "automated": automated, "reason": reason})

        restrictive = action is not ActionType.RESTORE
        refusal = self._refusal(user, automated, restrictive, reason, now)
        if refusal:
            return self._finish(row, "refused", refusal, initiator)
        if session is None:
            return self._finish(row, "failed", "no active session for user", initiator)
        if REQUIRED_CAPABILITY[action] not in self.adapter.capabilities():
            return self._finish(row, "unsupported",
                                f"gateway lacks capability {REQUIRED_CAPABILITY[action].value}", initiator)

        req = ActionRequest(action, Target(user.id, session.session_id, session.ip), speed_limit_mbps)
        if automated and restrictive:
            self.breaker.record_action(now)

        try:
            result = self.adapter.apply(req)
        except Exception as e:  # noqa: BLE001
            result = ApplyResult(False, f"adapter error: {e}")
        if not result.ok:
            self.breaker.record_failure(now)
            return self._finish(row, "failed", result.detail, initiator)

        row.applied_at = now
        try:
            vr = self.adapter.verify(req)
        except Exception as e:  # noqa: BLE001
            vr = VerifyResult(False, f"verification error: {e}")
        if vr.verified:
            return self._finish(row, "verified", vr.detail, initiator)
        self.breaker.record_failure(now)
        return self._finish(row, "unverified", vr.detail, initiator)

    # ---- convenience ---------------------------------------------------
    def handle_quota_exceeded(self, user: User) -> EnforcementAction | None:
        """Apply the configured quota action automatically. None = no network action."""
        cfg = self.policy.enforcement.quota_exceeded
        if cfg.action is QuotaAction.THROTTLE:
            return self.apply(user, ActionType.THROTTLE, "quota_exceeded", "system",
                              automated=True, speed_limit_mbps=cfg.speed_limit_mbps)
        if cfg.action is QuotaAction.SUSPEND:
            return self.apply(user, ActionType.SUSPEND, "quota_exceeded", "system", automated=True)
        self.audit.append("system", "enforcement.review_flagged",
                          {"user_id": user.id, "mode": cfg.action.value})
        return None

    def throttle(self, user: User, mbps: float, reason: str, admin: str) -> EnforcementAction:
        return self.apply(user, ActionType.THROTTLE, reason, admin, automated=False, speed_limit_mbps=mbps)

    def suspend(self, user: User, reason: str, admin: str) -> EnforcementAction:
        return self.apply(user, ActionType.SUSPEND, reason, admin, automated=False)

    def restore(self, user: User, reason: str, admin: str) -> EnforcementAction:
        return self.apply(user, ActionType.RESTORE, reason, admin, automated=False)

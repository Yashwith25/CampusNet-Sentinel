"""In-memory fakes so all business logic is testable without a real gateway or mail server."""
from app.adapters.base import (ActionRequest, ActionType, ApplyResult, Capability,
                               GatewayAdapter, VerifyResult)

LINE_RATE_MBPS = 100.0


class FakeGatewayAdapter(GatewayAdapter):
    def __init__(self, capabilities: set[Capability] | None = None):
        self._caps = set(Capability) if capabilities is None else set(capabilities)
        self.state: dict[str, dict] = {}     # session_id -> {"throttle": mbps} | {"suspended": True}
        self.calls: list[tuple[str, ActionRequest]] = []
        self.fail_apply = False              # apply returns ok=False
        self.raise_on_apply = False          # apply raises
        self.ineffective = False             # apply says ok but changes nothing

    def capabilities(self) -> set[Capability]:
        return set(self._caps)

    def apply(self, req: ActionRequest) -> ApplyResult:
        self.calls.append(("apply", req))
        if self.raise_on_apply:
            raise ConnectionError("gateway unreachable")
        if self.fail_apply:
            return ApplyResult(False, "gateway rejected request")
        if self.ineffective:
            return ApplyResult(True, "accepted (but nothing changed)")
        sid = req.target.session_id
        if req.action is ActionType.THROTTLE:
            self.state[sid] = {"throttle": req.speed_limit_mbps}
        elif req.action is ActionType.SUSPEND:
            self.state[sid] = {"suspended": True}
        else:
            self.state.pop(sid, None)
        return ApplyResult(True, "applied")

    def measure_mbps(self, session_id: str) -> float:
        s = self.state.get(session_id, {})
        if s.get("suspended"):
            return 0.0
        return float(s.get("throttle", LINE_RATE_MBPS))

    def verify(self, req: ActionRequest) -> VerifyResult:
        self.calls.append(("verify", req))
        measured = self.measure_mbps(req.target.session_id)
        if req.action is ActionType.THROTTLE:
            ok = measured <= (req.speed_limit_mbps or 0) * 1.1
        elif req.action is ActionType.SUSPEND:
            ok = measured == 0.0
        else:
            ok = measured >= LINE_RATE_MBPS * 0.9
        return VerifyResult(ok, f"measured {measured:.2f} Mbps", measured)

    def rollback(self, req: ActionRequest) -> ApplyResult:
        self.state.pop(req.target.session_id, None)
        return ApplyResult(True, "rolled back")


class FakeEmailSender:
    def __init__(self, fail_times: int = 0):
        self.outbox: list[tuple[str, str, str]] = []
        self.fail_times = fail_times

    def send(self, recipient: str, subject: str, body: str) -> None:
        if self.fail_times > 0:
            self.fail_times -= 1
            raise ConnectionError("smtp unavailable")
        self.outbox.append((recipient, subject, body))

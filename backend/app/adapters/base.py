"""Gateway adapter contract. Services depend on this, never on a specific product."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum


class ActionType(str, Enum):
    THROTTLE = "throttle"
    SUSPEND = "suspend"
    RESTORE = "restore"


class Capability(str, Enum):
    THROTTLE_SESSION = "throttle_session"
    SUSPEND_SESSION = "suspend_session"
    RESTORE_SESSION = "restore_session"


REQUIRED_CAPABILITY = {
    ActionType.THROTTLE: Capability.THROTTLE_SESSION,
    ActionType.SUSPEND: Capability.SUSPEND_SESSION,
    ActionType.RESTORE: Capability.RESTORE_SESSION,
}


@dataclass(frozen=True)
class Target:
    user_id: int
    session_id: str          # Acct-Session-Id
    ip: str | None = None


@dataclass(frozen=True)
class ActionRequest:
    action: ActionType
    target: Target
    speed_limit_mbps: float | None = None


@dataclass(frozen=True)
class ApplyResult:
    ok: bool
    detail: str = ""


@dataclass(frozen=True)
class VerifyResult:
    verified: bool
    detail: str = ""
    measured_mbps: float | None = None


class GatewayAdapter(ABC):
    @abstractmethod
    def capabilities(self) -> set[Capability]:
        """What this gateway REALLY supports. Anything absent is unsupported."""

    @abstractmethod
    def apply(self, req: ActionRequest) -> ApplyResult: ...

    @abstractmethod
    def verify(self, req: ActionRequest) -> VerifyResult:
        """Independent confirmation (e.g. measure real throughput), not the apply response."""

    @abstractmethod
    def rollback(self, req: ActionRequest) -> ApplyResult: ...

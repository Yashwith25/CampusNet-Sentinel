"""Guardrails: kill switch, lab boundary checks, circuit breaker, protected roles."""
import os
from collections import deque
from datetime import datetime
from ipaddress import ip_address, ip_network


class SafetyViolation(Exception):
    pass


def parse_networks(cidrs):
    return [ip_network(c) if isinstance(c, str) else c for c in cidrs]


def assert_target_in_lab(address: str, networks) -> None:
    """The real boundary. The YAML allowlist only states intent; this runs at runtime."""
    addr = ip_address(address)
    if not any(addr in net for net in parse_networks(networks)):
        raise SafetyViolation(f"target {address} is outside the lab subnets")


def assert_lab_attested(local_addresses: list[str], networks) -> None:
    """The runner must itself sit inside the lab network before it may run tests."""
    nets = parse_networks(networks)
    if not any(ip_address(a) in net for a in local_addresses for net in nets):
        raise SafetyViolation("test runner is not attached to a lab network; refusing to run")


def is_protected(role: str, protected_roles) -> bool:
    return role in {getattr(r, "value", r) for r in protected_roles}


class KillSwitch:
    """Stops automated enforcement and tests. Active if the flag is set in memory
    or the flag file exists (so it can be triggered from outside the process)."""

    def __init__(self, path: str | None = None):
        self.path = path
        self._flag = False

    def activate(self) -> None:
        self._flag = True
        if self.path:
            open(self.path, "a").close()

    def deactivate(self) -> None:
        self._flag = False
        if self.path and os.path.exists(self.path):
            os.remove(self.path)

    def is_active(self) -> bool:
        return self._flag or bool(self.path and os.path.exists(self.path))


class CircuitBreaker:
    """Opens (stops automatic enforcement) when too many automatic actions happen
    in a window, or when the gateway keeps failing. Only reset() closes it,
    so a human must look at why it tripped."""

    def __init__(self, max_actions: int, window_seconds: int, failure_threshold: int):
        self.max_actions = max_actions
        self.window = window_seconds
        self.failure_threshold = failure_threshold
        self._actions: deque[datetime] = deque()
        self._failures: deque[datetime] = deque()
        self.is_open = False
        self.reason = ""

    def _prune(self, now: datetime) -> None:
        for q in (self._actions, self._failures):
            while q and (now - q[0]).total_seconds() >= self.window:
                q.popleft()

    def allow(self, now: datetime) -> bool:
        self._prune(now)
        if self.is_open:
            return False
        if len(self._actions) >= self.max_actions:
            self.is_open, self.reason = True, "automatic action rate limit exceeded"
            return False
        return True

    def record_action(self, now: datetime) -> None:
        self._actions.append(now)

    def record_failure(self, now: datetime) -> None:
        self._failures.append(now)
        self._prune(now)
        if len(self._failures) >= self.failure_threshold:
            self.is_open, self.reason = True, "repeated gateway failures"

    def reset(self) -> None:
        self._actions.clear()
        self._failures.clear()
        self.is_open, self.reason = False, ""

from datetime import datetime, timedelta

import pytest

from app.core.safety import (CircuitBreaker, KillSwitch, SafetyViolation, assert_lab_attested,
                             assert_target_in_lab, is_protected)

LAB = ["10.77.0.0/16", "fd00:77::/48"]
T = datetime(2026, 12, 2, 10, 0, 0)


def test_target_inside_lab_ok():
    assert_target_in_lab("10.77.20.10", LAB)
    assert_target_in_lab("fd00:77::10", LAB)


@pytest.mark.parametrize("addr", ["8.8.8.8", "192.168.1.1", "10.78.0.1", "2001:4860:4860::8888"])
def test_target_outside_lab_blocked(addr):
    with pytest.raises(SafetyViolation):
        assert_target_in_lab(addr, LAB)


def test_attestation():
    assert_lab_attested(["192.168.1.9", "10.77.5.5"], LAB)
    with pytest.raises(SafetyViolation):
        assert_lab_attested(["192.168.1.9"], LAB)


def test_protected_roles():
    assert is_protected("it_admin", ["it_admin"])
    assert not is_protected("student", ["it_admin"])


def test_kill_switch_memory_and_file(tmp_path):
    f = tmp_path / "kill"
    ks = KillSwitch(str(f))
    assert not ks.is_active()
    f.touch()                                  # triggered from outside the process
    assert ks.is_active()
    f.unlink()
    ks.activate()
    assert ks.is_active() and f.exists()
    ks.deactivate()
    assert not ks.is_active() and not f.exists()


def test_breaker_trips_on_action_rate_and_stays_open():
    b = CircuitBreaker(max_actions=3, window_seconds=60, failure_threshold=5)
    for i in range(3):
        assert b.allow(T + timedelta(seconds=i))
        b.record_action(T + timedelta(seconds=i))
    assert not b.allow(T + timedelta(seconds=4)) and b.is_open
    assert not b.allow(T + timedelta(seconds=500))      # stays open until reset
    b.reset()
    assert b.allow(T + timedelta(seconds=600))


def test_breaker_window_expires():
    b = CircuitBreaker(max_actions=2, window_seconds=60, failure_threshold=5)
    b.record_action(T)
    b.record_action(T + timedelta(seconds=1))
    assert b.allow(T + timedelta(seconds=120))          # old actions aged out


def test_breaker_trips_on_failures():
    b = CircuitBreaker(max_actions=100, window_seconds=60, failure_threshold=3)
    for i in range(3):
        b.record_failure(T + timedelta(seconds=i))
    assert b.is_open and "failures" in b.reason

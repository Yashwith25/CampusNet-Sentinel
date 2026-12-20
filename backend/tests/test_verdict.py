import itertools
from app.testing.verdict import (ClientObs, Expected, GatewayEv, Reason,
                                 Verdict, evaluate)


def test_every_combination_returns_a_result():
    for e, c, g in itertools.product(Expected, ClientObs, GatewayEv):
        r = evaluate(e, c, g)
        assert isinstance(r.verdict, Verdict)
        if r.verdict is Verdict.PASS:
            assert r.reason is Reason.NONE
        if r.verdict is Verdict.INCONCLUSIVE:
            assert r.reason is not Reason.NONE


def test_deny_pass():
    assert evaluate(Expected.DENY, ClientObs.BLOCKED, GatewayEv.DENIED).verdict is Verdict.PASS


def test_deny_fail():
    assert evaluate(Expected.DENY, ClientObs.SUCCEEDED, GatewayEv.ALLOWED).verdict is Verdict.FAIL


def test_bypass_path_suspected():
    r = evaluate(Expected.DENY, ClientObs.SUCCEEDED, GatewayEv.NO_RECORD)
    assert (r.verdict, r.reason) == (Verdict.FAIL, Reason.BYPASS_PATH_SUSPECTED)


def test_conflict_is_inconclusive():
    r = evaluate(Expected.DENY, ClientObs.BLOCKED, GatewayEv.ALLOWED)
    assert (r.verdict, r.reason) == (Verdict.INCONCLUSIVE, Reason.EVIDENCE_CONFLICT)


def test_precondition_failure_wins():
    for g in GatewayEv:
        r = evaluate(Expected.DENY, ClientObs.PRECONDITION_FAILED, g)
        assert r.reason is Reason.PRECONDITION_FAILED


def test_missing_telemetry():
    r = evaluate(Expected.DENY, ClientObs.BLOCKED, GatewayEv.MISSING)
    assert r.reason is Reason.EVIDENCE_MISSING


def test_allow_control_false_block():
    r = evaluate(Expected.ALLOW, ClientObs.BLOCKED, GatewayEv.DENIED)
    assert (r.verdict, r.reason) == (Verdict.FAIL, Reason.FALSE_BLOCK)


def test_allow_pass():
    assert evaluate(Expected.ALLOW, ClientObs.SUCCEEDED, GatewayEv.ALLOWED).verdict is Verdict.PASS

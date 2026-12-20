from app.schemas.test_case import Repetition
from app.testing.aggregate import aggregate
from app.testing.verdict import Verdict as V

ALL = Repetition(runs=10)


def test_all_pass():
    a = aggregate([V.PASS] * 10, ALL)
    assert (a.verdict, a.success_ratio, a.flaky) == (V.PASS, 1.0, False)


def test_one_failure_fails_under_all_runs_match():
    assert aggregate([V.PASS] * 9 + [V.FAIL], ALL).verdict is V.FAIL


def test_flaky_detected():
    a = aggregate([V.PASS] * 7 + [V.FAIL] * 3, ALL)
    assert a.verdict is V.FAIL and a.flaky and a.success_ratio == 0.7


def test_rare_failure_is_not_flaky_but_still_fails():
    a = aggregate([V.PASS] * 19 + [V.FAIL], ALL)
    assert a.verdict is V.FAIL and not a.flaky


def test_inconclusive_only():
    assert aggregate([V.PASS] * 9 + [V.INCONCLUSIVE], ALL).verdict is V.INCONCLUSIVE


def test_fail_beats_inconclusive():
    assert aggregate([V.PASS] * 8 + [V.INCONCLUSIVE, V.FAIL], ALL).verdict is V.FAIL


def test_min_success_ratio():
    rep = Repetition(runs=10, pass_criterion="min_success_ratio", min_success_ratio=0.9)
    assert aggregate([V.PASS] * 9 + [V.FAIL], rep).verdict is V.PASS
    assert aggregate([V.PASS] * 8 + [V.FAIL] * 2, rep).verdict is V.FAIL

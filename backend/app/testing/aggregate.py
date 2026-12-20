"""Combine repeated runs into one verdict and a flakiness flag. Pure function."""
from dataclasses import dataclass

from app.schemas.test_case import Repetition
from app.testing.verdict import Verdict


@dataclass(frozen=True)
class Aggregate:
    verdict: Verdict
    success_ratio: float
    flaky: bool


def aggregate(verdicts: list[Verdict], rep: Repetition) -> Aggregate:
    if not verdicts:
        raise ValueError("no runs to aggregate")
    total = len(verdicts)
    passes = verdicts.count(Verdict.PASS)
    fails = verdicts.count(Verdict.FAIL)
    ratio = passes / total

    lo, hi = rep.flaky_if_ratio_between
    flaky = False
    if passes > 0 and fails > 0:
        conclusive_ratio = passes / (passes + fails)
        flaky = lo <= conclusive_ratio <= hi

    if rep.pass_criterion == "all_runs_match":
        if passes == total:
            v = Verdict.PASS
        elif fails > 0:
            v = Verdict.FAIL
        else:
            v = Verdict.INCONCLUSIVE
    else:
        if ratio >= (rep.min_success_ratio or 1.0):
            v = Verdict.PASS
        elif fails > 0:
            v = Verdict.FAIL
        else:
            v = Verdict.INCONCLUSIVE
    return Aggregate(v, ratio, flaky)

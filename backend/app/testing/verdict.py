"""Pure verdict function for M10 policy tests.

No I/O, no randomness: the same inputs always give the same verdict,
so every combination can be tested exhaustively.
"""
from dataclasses import dataclass
from enum import Enum


class Expected(str, Enum):
    ALLOW = "allow"
    DENY = "deny"


class ClientObs(str, Enum):
    BLOCKED = "blocked"
    SUCCEEDED = "succeeded"
    PRECONDITION_FAILED = "precondition_failed"  # control target unreachable
    MISSING = "missing"                          # agent gave no result


class GatewayEv(str, Enum):
    DENIED = "denied"
    ALLOWED = "allowed"
    NO_RECORD = "no_record"   # logs available, no matching entry for run_id
    MISSING = "missing"       # log source itself unavailable


class Verdict(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    INCONCLUSIVE = "inconclusive"


class Reason(str, Enum):
    NONE = "none"
    PRECONDITION_FAILED = "precondition_failed"
    EVIDENCE_MISSING = "evidence_missing"
    EVIDENCE_CONFLICT = "evidence_conflict"
    BYPASS_PATH_SUSPECTED = "bypass_path_suspected"
    FALSE_BLOCK = "false_block"


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    reason: Reason


def evaluate(expected: Expected, client: ClientObs, gateway: GatewayEv) -> Result:
    # 1. Cannot trust anything if the baseline/control failed.
    if client is ClientObs.PRECONDITION_FAILED:
        return Result(Verdict.INCONCLUSIVE, Reason.PRECONDITION_FAILED)

    # 2. Missing telemetry -> cannot establish what happened.
    if client is ClientObs.MISSING or gateway is GatewayEv.MISSING:
        return Result(Verdict.INCONCLUSIVE, Reason.EVIDENCE_MISSING)

    if expected is Expected.DENY:
        if client is ClientObs.BLOCKED and gateway is GatewayEv.DENIED:
            return Result(Verdict.PASS, Reason.NONE)
        if client is ClientObs.SUCCEEDED and gateway is GatewayEv.ALLOWED:
            return Result(Verdict.FAIL, Reason.NONE)
        # Client reached the target but the gateway never saw it:
        # a definite gap, traffic took a path outside the gateway.
        if client is ClientObs.SUCCEEDED and gateway is GatewayEv.NO_RECORD:
            return Result(Verdict.FAIL, Reason.BYPASS_PATH_SUSPECTED)
        if client is ClientObs.BLOCKED and gateway is GatewayEv.NO_RECORD:
            return Result(Verdict.INCONCLUSIVE, Reason.EVIDENCE_MISSING)
        return Result(Verdict.INCONCLUSIVE, Reason.EVIDENCE_CONFLICT)

    # expected ALLOW (positive control, measures false blocks)
    if client is ClientObs.SUCCEEDED and gateway is GatewayEv.ALLOWED:
        return Result(Verdict.PASS, Reason.NONE)
    if client is ClientObs.BLOCKED and gateway is GatewayEv.DENIED:
        return Result(Verdict.FAIL, Reason.FALSE_BLOCK)
    if gateway is GatewayEv.NO_RECORD:
        return Result(Verdict.INCONCLUSIVE, Reason.EVIDENCE_MISSING)
    return Result(Verdict.INCONCLUSIVE, Reason.EVIDENCE_CONFLICT)

"""Result schema: everything the evaluation metrics are computed from."""
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.policy import StrictModel
from app.testing.verdict import ClientObs, GatewayEv, Reason, Verdict


class RunRecord(StrictModel):
    run_id: str
    started_at: datetime
    ended_at: datetime
    client: ClientObs
    gateway: GatewayEv
    verdict: Verdict
    reason: Reason
    evidence_refs: list[str] = []


class PolicyTestResult(StrictModel):
    schema_version: Literal["1.1"] = "1.1"
    kind: Literal["PolicyTestResult"] = "PolicyTestResult"
    test_id: str
    test_version: int
    policy_id: str
    policy_version: int
    policy_hash: str
    environment_id: str
    subject: str
    runs: list[RunRecord] = Field(min_length=1)
    final_verdict: Verdict
    success_ratio: float = Field(ge=0, le=1)
    flaky: bool

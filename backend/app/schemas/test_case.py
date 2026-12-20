"""Policy test-case schema (verification)."""
from enum import Enum
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.policy import AccessPath, AddressFamily, Role, StrictModel
from app.testing.verdict import Expected


class Protocol(str, Enum):
    HTTPS = "https"
    HTTP = "http"
    QUIC = "quic"
    DNS = "dns"
    DOH = "doh"


class EvidenceSource(str, Enum):
    CLIENT_AGENT = "client_agent"
    GATEWAY_FIREWALL_LOG = "gateway_firewall_log"
    ZEEK_CONN = "zeek_conn"
    SURICATA_EVE = "suricata_eve"
    RADIUS_ACCOUNTING = "radius_accounting"


class TestMetadata(StrictModel):
    test_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    description: str = ""


class PolicyReference(StrictModel):
    policy_id: str
    expected_version: int = Field(ge=1)


class TestScope(StrictModel):
    environment_id: str
    role: Role
    access_path: AccessPath
    address_family: AddressFamily
    protocol: Protocol
    destination_class: str


class TestSafety(StrictModel):
    require_lab_attestation: Literal[True] = True
    deny_targets_outside_allowlist: Literal[True] = True
    external_network_access: Literal[False] = False
    kill_switch_required: Literal[True] = True
    cleanup_after_test: Literal[True] = True
    max_duration_seconds: int = Field(ge=1, le=300)
    max_requests: int = Field(ge=1, le=100)


class ExpectedOutcome(StrictModel):
    decision: Expected


class Verification(StrictModel):
    required_sources: list[EvidenceSource] = Field(min_length=2)
    optional_sources: list[EvidenceSource] = []
    on_evidence_disagreement: Literal["inconclusive"] = "inconclusive"
    evidence_window_seconds: int = Field(default=10, ge=1, le=300)
    max_clock_skew_ms: int = Field(default=500, ge=0)

    @model_validator(mode="after")
    def _independent(self):
        req = self.required_sources
        if len(set(req)) != len(req):
            raise ValueError("duplicate required source")
        if EvidenceSource.CLIENT_AGENT not in req:
            raise ValueError("client_agent must be a required source")
        if all(s is EvidenceSource.CLIENT_AGENT for s in req):
            raise ValueError("need at least one non-client evidence source")
        return self


class Repetition(StrictModel):
    runs: int = Field(default=10, ge=1, le=100)
    pass_criterion: Literal["all_runs_match", "min_success_ratio"] = "all_runs_match"
    min_success_ratio: float | None = Field(default=None, gt=0, le=1)
    flaky_if_ratio_between: tuple[float, float] = (0.1, 0.9)

    @model_validator(mode="after")
    def _checks(self):
        if self.pass_criterion == "min_success_ratio" and self.min_success_ratio is None:
            raise ValueError("min_success_ratio criterion needs min_success_ratio")
        lo, hi = self.flaky_if_ratio_between
        if not (0 <= lo < hi <= 1):
            raise ValueError("flaky_if_ratio_between must satisfy 0 <= lo < hi <= 1")
        return self


class PolicyTestCase(StrictModel):
    schema_version: Literal["1.1"]
    kind: Literal["PolicyTestCase"]
    metadata: TestMetadata
    policy_reference: PolicyReference
    scope: TestScope
    subject: str = Field(min_length=1)          # lab account used for the test
    target_id: str = Field(min_length=1)        # resolved via the environment
    control_target_id: str | None = None        # baseline reachability check
    safety: TestSafety
    expected: ExpectedOutcome
    verification: Verification
    repetition: Repetition = Repetition()

    @model_validator(mode="after")
    def _deny_needs_control(self):
        if self.expected.decision is Expected.DENY and not self.control_target_id:
            raise ValueError(
                "deny tests need a control_target_id: without a baseline, 'blocked' "
                "could just mean the server was down")
        if self.control_target_id == self.target_id:
            raise ValueError("control target must differ from the tested target")
        return self

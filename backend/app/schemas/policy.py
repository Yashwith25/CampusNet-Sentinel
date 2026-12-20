"""Policy schema (intent). Strict: unknown fields and unsafe values are rejected."""
from enum import Enum
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Role(str, Enum):
    STUDENT = "student"
    FACULTY = "faculty"
    IT_ADMIN = "it_admin"
    GUEST = "guest"


class AccessPath(str, Enum):
    WIRED_LAN = "wired_lan"
    CAMPUS_WIFI = "campus_wifi"
    MANAGED_ACCESS_POINT = "managed_access_point"


class AddressFamily(str, Enum):
    IPV4 = "ipv4"
    IPV6 = "ipv6"


class Action(str, Enum):
    ALLOW = "allow"
    DENY = "deny"


class UnknownServiceAction(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    ALLOW_AND_FLAG = "allow_and_flag"


class Period(str, Enum):
    DAILY = "daily"
    MONTHLY = "monthly"


class ThresholdAction(str, Enum):
    NOTIFY_STUDENT = "notify_student"
    NOTIFY_STUDENT_AND_STAFF = "notify_student_and_staff"
    APPLY_QUOTA_ENFORCEMENT = "apply_quota_enforcement"


class QuotaAction(str, Enum):
    THROTTLE = "throttle"
    SUSPEND = "suspend"
    REQUIRE_REVIEW = "require_review"
    NOTIFY_ONLY = "notify_only"


_UNITS = {"B": 1, "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3, "TiB": 1024**4}


class Size(StrictModel):
    """Explicit binary units only, so 'GB vs GiB' ambiguity cannot occur."""
    value: float = Field(gt=0)
    unit: Literal["B", "KiB", "MiB", "GiB", "TiB"]

    def to_bytes(self) -> int:
        return int(round(self.value * _UNITS[self.unit]))


class PolicyMetadata(StrictModel):
    policy_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    enabled: bool = True
    description: str = ""
    owner_role: Role


class Scope(StrictModel):
    roles: list[Role] = Field(min_length=1)
    access_paths: list[AccessPath] = Field(min_length=1)
    address_families: list[AddressFamily] = Field(min_length=1)


class Restriction(StrictModel):
    rule_id: str = Field(min_length=1)
    destination_class: str = Field(min_length=1)
    action: Action
    priority: int = Field(ge=1)
    enforce_at_gateway: bool = True
    log_decision: bool = True


class NetworkRules(StrictModel):
    default_action: Action
    unknown_service_action: UnknownServiceAction
    restrictions: list[Restriction] = []

    @model_validator(mode="after")
    def _no_ambiguity(self):
        ids = [r.rule_id for r in self.restrictions]
        prios = [r.priority for r in self.restrictions]
        classes = [r.destination_class for r in self.restrictions]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate rule_id")
        if len(set(prios)) != len(prios):
            raise ValueError("duplicate rule priority (ambiguous precedence)")
        if len(set(classes)) != len(classes):
            raise ValueError("destination_class appears in more than one rule (ambiguous)")
        return self


class WarningThreshold(StrictModel):
    percent: int = Field(ge=1, le=1000)
    action: ThresholdAction


class UsageQuota(StrictModel):
    enabled: bool = True
    period: Period
    timezone: str
    limit: Size
    count_upload: bool = True
    count_download: bool = True
    excluded_destination_classes: list[str] = []
    exclusion_requires_verified_classification: Literal[True] = True
    warning_thresholds: list[WarningThreshold] = Field(min_length=1)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"unknown timezone {v!r}")
        return v

    @model_validator(mode="after")
    def _thresholds(self):
        pcts = [t.percent for t in self.warning_thresholds]
        if pcts != sorted(set(pcts)):
            raise ValueError("thresholds must be unique and in ascending order")
        if not (self.count_upload or self.count_download):
            raise ValueError("at least one of count_upload/count_download must be true")
        if self.enabled and not any(
            t.action is ThresholdAction.APPLY_QUOTA_ENFORCEMENT for t in self.warning_thresholds
        ):
            raise ValueError("an enabled quota needs a threshold with apply_quota_enforcement")
        return self


class QuotaExceededAction(StrictModel):
    action: QuotaAction
    speed_limit_mbps: float | None = Field(default=None, gt=0)
    suspend_minutes: int | None = Field(default=None, gt=0)
    require_gateway_confirmation: bool = True

    @model_validator(mode="after")
    def _params(self):
        if self.action is QuotaAction.THROTTLE and self.speed_limit_mbps is None:
            raise ValueError("throttle requires speed_limit_mbps")
        if self.action is QuotaAction.SUSPEND and self.suspend_minutes is None:
            raise ValueError("suspend requires suspend_minutes")
        return self


class EnforcementPolicy(StrictModel):
    quota_exceeded: QuotaExceededAction
    uncertain_ai_detection: Literal["notify_only"] = "notify_only"
    allow_administrator_override: bool = True
    require_reason_for_override: bool = True


class AutomationSafety(StrictModel):
    protected_roles: list[Role]
    ai_anomaly_score_alone_may_block: Literal[False] = False
    require_audit_record: Literal[True] = True
    circuit_breaker_enabled: bool = True
    max_automatic_actions_per_minute: int = Field(default=20, ge=1)

    @model_validator(mode="after")
    def _admins_protected(self):
        if Role.IT_ADMIN not in self.protected_roles:
            raise ValueError("it_admin must always be a protected role")
        return self


class Privacy(StrictModel):
    collect_packet_payloads: Literal[False] = False
    pseudonymize_analytics: bool = True
    audit_administrator_access: bool = True
    retention_days: int = Field(ge=1)


class NetworkPolicy(StrictModel):
    schema_version: Literal["1.1"]
    kind: Literal["NetworkPolicy"]
    metadata: PolicyMetadata
    scope: Scope
    network_rules: NetworkRules
    usage_quota: UsageQuota
    enforcement: EnforcementPolicy
    automation_safety: AutomationSafety
    privacy: Privacy

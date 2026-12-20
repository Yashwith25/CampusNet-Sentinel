"""Load YAML files and cross-validate policy, environment and test case."""
import hashlib
from pathlib import Path

import yaml

from app.schemas.environment import Environment
from app.schemas.policy import Action, NetworkPolicy, UnknownServiceAction
from app.schemas.test_case import PolicyTestCase
from app.testing.verdict import Expected


class ConfigError(ValueError):
    """File problems and cross-file inconsistencies. (Schema errors raise
    pydantic.ValidationError.)"""


def _read(path) -> tuple[dict, bytes]:
    raw = Path(path).read_bytes()
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        raise ConfigError(f"{path}: invalid YAML: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: top level must be a mapping")
    return data, raw


def load_policy(path) -> tuple[NetworkPolicy, str]:
    data, raw = _read(path)
    return NetworkPolicy.model_validate(data), hashlib.sha256(raw).hexdigest()


def load_environment(path) -> Environment:
    data, _ = _read(path)
    return Environment.model_validate(data)


def load_test_case(path) -> PolicyTestCase:
    data, _ = _read(path)
    return PolicyTestCase.model_validate(data)


def expected_decision(policy: NetworkPolicy, destination_class: str) -> Expected:
    """What the policy says should happen for this destination class."""
    for r in policy.network_rules.restrictions:
        if r.destination_class == destination_class:
            return Expected.DENY if r.action is Action.DENY else Expected.ALLOW
    if destination_class == "unknown":
        return (Expected.DENY
                if policy.network_rules.unknown_service_action is UnknownServiceAction.DENY
                else Expected.ALLOW)
    return Expected.DENY if policy.network_rules.default_action is Action.DENY else Expected.ALLOW


def cross_validate(test: PolicyTestCase, policy: NetworkPolicy, env: Environment) -> None:
    ref, sc = test.policy_reference, test.scope
    if ref.policy_id != policy.metadata.policy_id:
        raise ConfigError(f"test references policy {ref.policy_id!r}, got {policy.metadata.policy_id!r}")
    if ref.expected_version != policy.metadata.version:
        raise ConfigError(f"test expects policy v{ref.expected_version}, loaded v{policy.metadata.version}")
    if sc.environment_id != env.environment_id:
        raise ConfigError("test environment_id does not match the loaded environment")
    if sc.role not in policy.scope.roles:
        raise ConfigError(f"role {sc.role.value} is not in the policy scope")
    if sc.access_path not in policy.scope.access_paths:
        raise ConfigError(f"access path {sc.access_path.value} is not in the policy scope")
    if sc.address_family not in policy.scope.address_families:
        raise ConfigError(f"address family {sc.address_family.value} is not in the policy scope")

    target = env.target(test.target_id)
    if target is None:
        raise ConfigError(f"unknown target_id {test.target_id!r}")
    if target.destination_class != sc.destination_class:
        raise ConfigError("target destination_class does not match the test scope")
    want_v = 4 if sc.address_family.value == "ipv4" else 6
    if target.address.version != want_v:
        raise ConfigError("target address family does not match the test scope")

    if test.control_target_id is not None and env.target(test.control_target_id) is None:
        raise ConfigError(f"unknown control_target_id {test.control_target_id!r}")

    acct = env.account(test.subject)
    if acct is None:
        raise ConfigError(f"unknown lab subject {test.subject!r}")
    if acct.role is not sc.role:
        raise ConfigError("lab subject role does not match the test scope role")

    want = expected_decision(policy, sc.destination_class)
    if test.expected.decision is not want:
        raise ConfigError(
            f"test expects {test.expected.decision.value} but the policy says {want.value} "
            f"for {sc.destination_class!r}")

import copy

import pytest
import yaml
from pydantic import ValidationError

from app.schemas.environment import Environment
from app.schemas.loader import (ConfigError, cross_validate, expected_decision,
                                load_environment, load_policy, load_test_case)
from app.schemas.policy import NetworkPolicy, Size
from app.schemas.test_case import PolicyTestCase
from app.testing.verdict import Expected
from conftest import ALLOW_TEST_FILE, ENV_FILE, POLICY_FILE, TEST_FILE


def pol():
    return yaml.safe_load(POLICY_FILE.read_text())


def env():
    return yaml.safe_load(ENV_FILE.read_text())


def tc():
    return yaml.safe_load(TEST_FILE.read_text())


# ---------- the shipped example files must be valid ----------
def test_example_files_load():
    policy, digest = load_policy(POLICY_FILE)
    environment = load_environment(ENV_FILE)
    for f in (TEST_FILE, ALLOW_TEST_FILE):
        cross_validate(load_test_case(f), policy, environment)
    assert len(digest) == 64


def test_size_is_exact_binary():
    assert Size(value=30, unit="GiB").to_bytes() == 30 * 1024**3 == 32212254720


# ---------- policy rejections ----------
def test_typo_field_rejected():
    d = pol()
    d["network_rules"]["restrictions"][0]["enforce_at_gatway"] = True
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


@pytest.mark.parametrize("bad", [{"value": 30, "unit": "GB"}, {"value": 30}, {"unit": "GiB"},
                                 {"value": 0, "unit": "GiB"}, 30])
def test_quota_limit_needs_explicit_valid_unit(bad):
    d = pol()
    d["usage_quota"]["limit"] = bad
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_ai_alone_may_not_block():
    d = pol()
    d["automation_safety"]["ai_anomaly_score_alone_may_block"] = True
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_payload_collection_rejected():
    d = pol()
    d["privacy"]["collect_packet_payloads"] = True
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_admin_must_be_protected():
    d = pol()
    d["automation_safety"]["protected_roles"] = ["guest"]
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_duplicate_priority_rejected():
    d = pol()
    d["network_rules"]["restrictions"][1]["priority"] = 10
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_duplicate_destination_class_rejected():
    d = pol()
    d["network_rules"]["restrictions"][1]["destination_class"] = "restricted_social_media"
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_unknown_service_action_is_explicit_and_validated():
    d = pol()
    d["network_rules"]["unknown_service_action"] = "use_role_default_policy"
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_throttle_needs_speed():
    d = pol()
    del d["enforcement"]["quota_exceeded"]["speed_limit_mbps"]
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


def test_thresholds_must_be_ascending_and_enforce():
    d = pol()
    d["usage_quota"]["warning_thresholds"] = [{"percent": 95, "action": "notify_student"},
                                               {"percent": 80, "action": "notify_student"}]
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)
    d = pol()
    d["usage_quota"]["warning_thresholds"] = [{"percent": 80, "action": "notify_student"}]
    with pytest.raises(ValidationError):       # enabled quota never enforces
        NetworkPolicy.model_validate(d)


def test_bad_timezone_rejected():
    d = pol()
    d["usage_quota"]["timezone"] = "Mars/Olympus"
    with pytest.raises(ValidationError):
        NetworkPolicy.model_validate(d)


# ---------- environment rejections ----------
def test_public_subnet_rejected():
    d = env()
    d["lab_subnets"] = ["8.8.8.0/24"]
    d["targets"] = [{"target_id": "t", "address": "8.8.8.8", "destination_class": "x"}]
    with pytest.raises(ValidationError):
        Environment.model_validate(d)


def test_target_outside_subnet_rejected():
    d = env()
    d["targets"][0]["address"] = "192.168.1.5"
    with pytest.raises(ValidationError):
        Environment.model_validate(d)


# ---------- test-case rejections ----------
def test_deny_test_needs_control_target():
    d = tc()
    del d["control_target_id"]
    with pytest.raises(ValidationError):
        PolicyTestCase.model_validate(d)


def test_need_independent_evidence_source():
    d = tc()
    d["verification"]["required_sources"] = ["client_agent", "client_agent"]
    with pytest.raises(ValidationError):
        PolicyTestCase.model_validate(d)
    d["verification"]["required_sources"] = ["gateway_firewall_log", "zeek_conn"]
    with pytest.raises(ValidationError):       # client_agent missing
        PolicyTestCase.model_validate(d)


def test_unsafe_safety_flags_rejected():
    d = tc()
    d["safety"]["external_network_access"] = True
    with pytest.raises(ValidationError):
        PolicyTestCase.model_validate(d)
    d = tc()
    d["safety"]["max_duration_seconds"] = 100000
    with pytest.raises(ValidationError):
        PolicyTestCase.model_validate(d)


# ---------- cross-file validation ----------
@pytest.fixture
def loaded():
    return load_policy(POLICY_FILE)[0], load_environment(ENV_FILE), tc()


def _x(loaded, mutate):
    policy, environment, d = loaded
    d = copy.deepcopy(d)
    mutate(d)
    cross_validate(PolicyTestCase.model_validate(d), policy, environment)


def test_cross_wrong_policy_version(loaded):
    with pytest.raises(ConfigError):
        _x(loaded, lambda d: d["policy_reference"].update(expected_version=2))


def test_cross_unknown_target(loaded):
    with pytest.raises(ConfigError):
        _x(loaded, lambda d: d.update(target_id="nope"))


def test_cross_target_class_mismatch(loaded):
    with pytest.raises(ConfigError):
        _x(loaded, lambda d: d.update(target_id="lab-academic-01", control_target_id="lab-restricted-01"))


def test_cross_family_mismatch(loaded):
    with pytest.raises(ConfigError):           # ipv6 scope but ipv4 target
        _x(loaded, lambda d: d["scope"].update(address_family="ipv6"))


def test_cross_subject_role_mismatch(loaded):
    with pytest.raises(ConfigError):
        _x(loaded, lambda d: d.update(subject="lab-faculty-01"))


def test_cross_expectation_contradicts_policy(loaded):
    with pytest.raises(ConfigError):
        _x(loaded, lambda d: d["expected"].update(decision="allow"))


def test_cross_role_not_in_policy_scope(loaded):
    def m(d):
        d["scope"]["role"] = "faculty"
        d["subject"] = "lab-faculty-01"
    with pytest.raises(ConfigError):
        _x(loaded, m)


def test_expected_decision_from_policy():
    policy, _ = load_policy(POLICY_FILE)
    assert expected_decision(policy, "restricted_social_media") is Expected.DENY
    assert expected_decision(policy, "academic_services") is Expected.ALLOW
    assert expected_decision(policy, "something_else") is Expected.ALLOW   # default allow
    assert expected_decision(policy, "unknown") is Expected.ALLOW          # allow_and_flag

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_missing_required_settings_fail(monkeypatch):
    monkeypatch.delenv("CNS_DATABASE_URL", raising=False)
    monkeypatch.delenv("CNS_LAB_SUBNETS", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_valid_settings(monkeypatch):
    monkeypatch.setenv("CNS_DATABASE_URL", "sqlite://")
    monkeypatch.setenv("CNS_LAB_SUBNETS", "10.77.0.0/16, fd00:77::/48")
    monkeypatch.setenv("CNS_STAFF_RECIPIENTS", "a@x.local, b@x.local")
    s = Settings(_env_file=None)
    assert len(s.lab_networks) == 2
    assert s.staff_list == ["a@x.local", "b@x.local"]


def test_bad_subnet_rejected(monkeypatch):
    monkeypatch.setenv("CNS_DATABASE_URL", "sqlite://")
    monkeypatch.setenv("CNS_LAB_SUBNETS", "not-a-network")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)

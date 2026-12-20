from typer.testing import CliRunner

from app.cli import app
from conftest import ENV_FILE, POLICY_FILE, TEST_FILE

runner = CliRunner()


def test_validate_policy_ok():
    r = runner.invoke(app, ["validate-policy", str(POLICY_FILE)])
    assert r.exit_code == 0 and "student-network-standard" in r.output


def test_validate_policy_invalid(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: '1.1'\nkind: NetworkPolicy\n")
    r = runner.invoke(app, ["validate-policy", str(bad)])
    assert r.exit_code == 1 and "INVALID" in r.output


def test_validate_test_ok():
    r = runner.invoke(app, ["validate-test", str(TEST_FILE), "--policy", str(POLICY_FILE),
                            "--env", str(ENV_FILE)])
    assert r.exit_code == 0, r.output


def test_db_init_and_audit_verify(tmp_path, monkeypatch):
    monkeypatch.setenv("CNS_DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
    monkeypatch.setenv("CNS_LAB_SUBNETS", "10.77.0.0/16")
    assert runner.invoke(app, ["db-init"]).exit_code == 0
    r = runner.invoke(app, ["audit-verify"])
    assert r.exit_code == 0 and "OK" in r.output

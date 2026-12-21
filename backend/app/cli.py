"""Admin command-line interface (first interface; a web API is added later)."""
import typer
from sqlalchemy import select

from app.core.audit import AuditLogger
from app.core.config import get_settings
from app.core.db import init_db, make_engine, make_session_factory
from app.models.user import User
from app.schemas.loader import (ConfigError, cross_validate, load_environment,
                                load_policy, load_test_case)
from app.services.module1 import Module1Error, Module1Service

app = typer.Typer(help="CampusNet Sentinel admin CLI", no_args_is_help=True)


@app.command("db-init")
def db_init() -> None:
    """Create all database tables."""
    init_db(make_engine(get_settings().database_url))
    typer.echo("database initialised")


@app.command("create-admin")
def create_admin(
    institutional_id: str = typer.Option(...),
    full_name: str = typer.Option(...),
    email: str = typer.Option(...),
    password: str = typer.Option(..., prompt=True, hide_input=True),
    department: str = typer.Option("IT"),
) -> None:
    """Create an initial IT administrator account."""
    Session = make_session_factory(make_engine(get_settings().database_url))
    try:
        with Session() as db:
            Module1Service(db).create_admin(
                institutional_id, full_name, email, password, department)
            db.commit()
    except Module1Error as exc:
        typer.echo(f"ERROR: {exc.detail}")
        raise typer.Exit(1)
    typer.echo("administrator created")


@app.command("validate-policy")
def validate_policy(path: str) -> None:
    """Validate a policy YAML file."""
    try:
        policy, digest = load_policy(path)
    except Exception as e:  # noqa: BLE001
        typer.echo(f"INVALID: {e}")
        raise typer.Exit(1)
    typer.echo(f"OK  {policy.metadata.policy_id} v{policy.metadata.version}  sha256={digest[:12]}")


@app.command("validate-test")
def validate_test(path: str, policy: str = typer.Option(...), env: str = typer.Option(...)) -> None:
    """Validate a test case and cross-check it against its policy and environment."""
    try:
        pol, _ = load_policy(policy)
        environment = load_environment(env)
        test = load_test_case(path)
        cross_validate(test, pol, environment)
    except (ConfigError, Exception) as e:  # noqa: BLE001
        typer.echo(f"INVALID: {e}")
        raise typer.Exit(1)
    typer.echo(f"OK  {test.metadata.test_id} v{test.metadata.version}")


@app.command("audit-verify")
def audit_verify() -> None:
    """Verify the audit-log hash chain."""
    Session = make_session_factory(make_engine(get_settings().database_url))
    with Session() as db:
        report = AuditLogger(db).verify_chain()
    if report.ok:
        typer.echo(f"audit chain OK ({report.checked} entries)")
    else:
        typer.echo(f"audit chain BROKEN at entry {report.first_bad_id}: {report.problem}")
        raise typer.Exit(2)


@app.command("list-users")
def list_users() -> None:
    """List registered users."""
    Session = make_session_factory(make_engine(get_settings().database_url))
    with Session() as db:
        for u in db.scalars(select(User).order_by(User.id)):
            typer.echo(f"{u.institutional_id}\t{u.role}\t{u.status}")


if __name__ == "__main__":
    app()

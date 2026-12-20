from datetime import datetime, timezone

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """UTC time stored as naive datetime everywhere. Timezones are applied only
    when computing quota period boundaries."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

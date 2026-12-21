from datetime import datetime, timezone

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """Return an aware UTC timestamp for all application-generated dates."""
    return datetime.now(timezone.utc)

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utcnow


class QuotaEvent(Base):
    """A threshold that has fired. The unique constraint makes
    'fires exactly once per period' a database guarantee."""
    __tablename__ = "quota_events"
    __table_args__ = (UniqueConstraint("user_id", "period_key", "threshold_percent"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    period_key: Mapped[str] = mapped_column(String(16))
    threshold_percent: Mapped[int] = mapped_column()
    usage_bytes: Mapped[int] = mapped_column(BigInteger)
    fired_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

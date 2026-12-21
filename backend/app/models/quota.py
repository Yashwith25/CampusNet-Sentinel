from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.models.base import Base, utcnow


class QuotaEvent(Base):
    """A threshold that has fired. The unique constraint makes
    'fires exactly once per period' a database guarantee."""
    __tablename__ = "quota_events"
    __table_args__ = (
        UniqueConstraint("user_id", "quota_period", "threshold_percentage",
                         name="uq_quota_event_threshold"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    quota_period: Mapped[str] = mapped_column(String(16))
    threshold_percentage: Mapped[int] = mapped_column()
    usage_bytes: Mapped[int] = mapped_column(BigInteger)
    quota_limit_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), default="threshold")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow)

    period_key = synonym("quota_period")
    threshold_percent = synonym("threshold_percentage")
    fired_at = synonym("created_at")

    user = relationship("User", back_populates="quota_events")

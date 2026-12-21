from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class UsageCounter(Base):
    """Raw cumulative counters as reported, plus the computed increment."""
    __tablename__ = "usage_counters"
    __table_args__ = (Index("ix_usage_session_time", "session_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    raw_in: Mapped[int] = mapped_column(BigInteger)     # full counter incl. Gigawords
    raw_out: Mapped[int] = mapped_column(BigInteger)
    delta_in: Mapped[int] = mapped_column(BigInteger)
    delta_out: Mapped[int] = mapped_column(BigInteger)
    outcome: Mapped[str] = mapped_column(String(16))    # first | normal | reset
    input_octets: Mapped[int] = mapped_column(BigInteger)
    output_octets: Mapped[int] = mapped_column(BigInteger)
    input_gigawords: Mapped[int] = mapped_column(BigInteger, default=0)
    output_gigawords: Mapped[int] = mapped_column(BigInteger, default=0)
    total_bytes: Mapped[int] = mapped_column(BigInteger)

    session = relationship("NetSession", back_populates="usage_counters")

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.models.base import Base


class NetSession(Base):
    """One authenticated network session. The identity anchor (not the IP)."""
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True, index=True)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    access_method: Mapped[str] = mapped_column(String(32), default="wifi")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)

    acct_session_id = synonym("session_id")
    start_time = synonym("started_at")
    end_time = synonym("ended_at")
    session_status = synonym("status")
    access_type = synonym("access_method")

    user = relationship("User", back_populates="sessions")
    device = relationship("Device", back_populates="sessions")
    ip_assignments = relationship(
        "IPAssignment", back_populates="session", cascade="all, delete-orphan")
    usage_counters = relationship(
        "UsageCounter", back_populates="session", cascade="all, delete-orphan")
    flow_events = relationship("FlowEvent", back_populates="session")

    @property
    def ip_address(self) -> str | None:
        return self.ip

    @ip_address.setter
    def ip_address(self, value: str | None) -> None:
        self.ip = value

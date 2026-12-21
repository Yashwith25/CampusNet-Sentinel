from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.models.base import Base, utcnow


class IPAssignment(Base):
    __tablename__ = "ip_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    ip_address: Mapped[str] = mapped_column(String(45), index=True)
    address_family: Mapped[str] = mapped_column(String(8))
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow)
    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    assignment_status: Mapped[str] = mapped_column(
        String(16), default="assigned", index=True)

    status = synonym("assignment_status")

    session = relationship("NetSession", back_populates="ip_assignments")

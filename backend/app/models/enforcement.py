from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.models.base import Base


class EnforcementAction(Base):
    """Result of an enforcement, not just the request.
    status: requested | refused | unsupported | failed | applied | unverified | verified"""
    __tablename__ = "enforcement_actions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    action_type: Mapped[str] = mapped_column(String(16))
    params: Mapped[str] = mapped_column(Text, default="{}")
    action_reason: Mapped[str] = mapped_column(Text, default="")
    initiator: Mapped[str] = mapped_column(String(64))
    automated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    enforcement_status: Mapped[str] = mapped_column(
        String(16), default="requested", index=True)
    gateway_response: Mapped[str] = mapped_column(Text, default="")
    verification_result: Mapped[str] = mapped_column(Text, default="")

    action = synonym("action_type")
    reason = synonym("action_reason")
    requested_at = synonym("created_at")
    applied_at = synonym("completed_at")
    status = synonym("enforcement_status")
    verify_detail = synonym("verification_result")

    user = relationship("User", back_populates="enforcement_actions")

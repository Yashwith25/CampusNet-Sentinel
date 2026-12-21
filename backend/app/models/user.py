from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.models.base import Base, utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    institutional_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(128))
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(256), nullable=True)
    role: Mapped[str] = mapped_column(String(32))          # assigned by server
    department: Mapped[str | None] = mapped_column(String(128), nullable=True)
    account_status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    name = synonym("full_name")
    status = synonym("account_status")

    devices = relationship("Device", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("NetSession", back_populates="user", cascade="all, delete-orphan")
    quota_events = relationship("QuotaEvent", back_populates="user", cascade="all, delete-orphan")
    enforcement_actions = relationship(
        "EnforcementAction", back_populates="user", cascade="all, delete-orphan")
    flow_events = relationship("FlowEvent", back_populates="user")
    registration_requests = relationship("RegistrationRequest", back_populates="user")
    notifications = relationship("Notification", back_populates="user")

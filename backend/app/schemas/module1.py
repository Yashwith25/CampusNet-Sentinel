from datetime import datetime
from enum import Enum
from ipaddress import ip_address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Role(str, Enum):
    STUDENT = "student"
    FACULTY = "faculty"
    IT_ADMIN = "it_admin"
    GUEST = "guest"


class RegistrationRole(str, Enum):
    STUDENT = "student"
    FACULTY = "faculty"
    GUEST = "guest"


class AccountStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class RegistrationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class DeviceStatus(str, Enum):
    REGISTERED = "registered"
    SUSPENDED = "suspended"
    RETIRED = "retired"


class SessionStatus(str, Enum):
    ACTIVE = "active"
    ENDED = "ended"
    SUSPENDED = "suspended"


class AssignmentStatus(str, Enum):
    ASSIGNED = "assigned"
    RELEASED = "released"


class LoginRequest(BaseModel):
    institutional_id: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class UserCreate(BaseModel):
    institutional_id: str = Field(min_length=3, max_length=64)
    full_name: str = Field(min_length=2, max_length=128)
    email: str = Field(min_length=5, max_length=256)
    password: str = Field(min_length=8, max_length=128)
    role: RegistrationRole
    department: str = Field(min_length=2, max_length=128)

    @field_validator("institutional_id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not value.replace("-", "").replace("_", "").isalnum():
            raise ValueError("institutional ID may contain only letters, digits, '-' and '_'")
        return value.upper()

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if value.count("@") != 1 or "." not in value.rsplit("@", 1)[1]:
            raise ValueError("invalid email address")
        return value.lower()


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=128)
    email: str | None = Field(default=None, min_length=5, max_length=256)
    role: Role | None = None
    department: str | None = Field(default=None, min_length=2, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is not None and (value.count("@") != 1 or "." not in value.rsplit("@", 1)[1]):
            raise ValueError("invalid email address")
        return value.lower() if value is not None else None


class UserStatusUpdate(BaseModel):
    account_status: AccountStatus


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institutional_id: str
    full_name: str
    email: str | None
    role: Role
    department: str | None
    account_status: AccountStatus
    created_at: datetime
    updated_at: datetime


class RegistrationCreate(BaseModel):
    institutional_id: str = Field(min_length=3, max_length=64)
    full_name: str = Field(min_length=2, max_length=128)
    email: str = Field(min_length=5, max_length=256)
    password: str = Field(min_length=8, max_length=128)
    requested_role: RegistrationRole
    department: str = Field(min_length=2, max_length=128)

    @field_validator("institutional_id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not value.replace("-", "").replace("_", "").isalnum():
            raise ValueError("institutional ID may contain only letters, digits, '-' and '_'")
        return value.upper()

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if value.count("@") != 1 or "." not in value.rsplit("@", 1)[1]:
            raise ValueError("invalid email address")
        return value.lower()


class RegistrationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institutional_id: str
    full_name: str
    email: str
    requested_role: RegistrationRole
    department: str
    registration_status: RegistrationStatus
    submitted_at: datetime
    reviewed_at: datetime | None
    reviewed_by: str | None
    rejection_reason: str | None
    user_id: int | None


class RegistrationReject(BaseModel):
    reason: str = Field(min_length=3, max_length=512)


class DeviceCreate(BaseModel):
    user_id: int
    device_identifier: str = Field(min_length=2, max_length=128)
    device_name: str = Field(min_length=2, max_length=128)
    mac_address: str | None = Field(default=None, max_length=17)
    device_type: str = Field(min_length=2, max_length=32)


class DeviceUpdate(BaseModel):
    device_name: str | None = Field(default=None, min_length=2, max_length=128)
    mac_address: str | None = Field(default=None, max_length=17)
    device_type: str | None = Field(default=None, min_length=2, max_length=32)
    registration_status: DeviceStatus | None = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    device_identifier: str
    device_name: str
    mac_address: str | None
    device_type: str
    registration_status: DeviceStatus
    created_at: datetime
    updated_at: datetime


class SessionCreate(BaseModel):
    user_id: int
    device_id: int | None = None
    acct_session_id: str = Field(min_length=2, max_length=128)
    start_time: datetime | None = None
    access_type: str = Field(default="wifi", min_length=2, max_length=32)
    ip_address: str | None = None

    @field_validator("ip_address")
    @classmethod
    def validate_ip(cls, value: str | None) -> str | None:
        if value is not None:
            ip_address(value)
        return value


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    acct_session_id: str
    user_id: int
    device_id: int | None
    start_time: datetime
    end_time: datetime | None
    session_status: SessionStatus
    access_type: str
    ip_address: str | None


class IPAssignmentCreate(BaseModel):
    session_id: int
    ip_address: str

    @field_validator("ip_address")
    @classmethod
    def validate_ip(cls, value: str) -> str:
        ip_address(value)
        return value


class IPAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    ip_address: str
    address_family: str
    assigned_at: datetime
    released_at: datetime | None
    assignment_status: AssignmentStatus


class DashboardStats(BaseModel):
    total_users: int
    student_count: int
    faculty_count: int
    guest_count: int
    active_accounts: int
    registered_devices: int
    active_sessions: int
    pending_registrations: int

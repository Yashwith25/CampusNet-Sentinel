from datetime import datetime
from ipaddress import ip_address

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import AuditLogger
from app.core.auth import hash_password, verify_password
from app.models.base import utcnow
from app.models.device import Device
from app.models.ip_assignment import IPAssignment
from app.models.registration import RegistrationRequest, RosterEntry
from app.models.session import NetSession
from app.models.user import User
from app.schemas.module1 import (
    DeviceCreate, DeviceUpdate, IPAssignmentCreate, RegistrationCreate,
    RegistrationReject, SessionCreate, UserCreate, UserStatusUpdate, UserUpdate,
)


class Module1Error(ValueError):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class Module1Service:
    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditLogger(db)

    @staticmethod
    def _enum_value(value) -> str:
        return value.value if hasattr(value, "value") else str(value)

    def _get_user(self, user_id: int) -> User:
        user = self.db.get(User, user_id)
        if user is None:
            raise Module1Error("user not found", 404)
        return user

    def _get_device(self, device_id: int) -> Device:
        device = self.db.get(Device, device_id)
        if device is None:
            raise Module1Error("device not found", 404)
        return device

    def _get_session(self, session_id: int) -> NetSession:
        session = self.db.get(NetSession, session_id)
        if session is None:
            raise Module1Error("session not found", 404)
        return session

    def _ensure_unique_identity(self, institutional_id: str, email: str,
                                *, exclude_user_id: int | None = None) -> None:
        query = select(User).where(or_(
            User.institutional_id == institutional_id,
            User.email == email,
        ))
        if exclude_user_id is not None:
            query = query.where(User.id != exclude_user_id)
        if self.db.scalars(query).first():
            raise Module1Error("institutional ID or email already exists", 409)

    def create_user(self, data: UserCreate, actor: str = "self") -> User:
        institutional_id = data.institutional_id.upper()
        email = data.email.lower()
        self._ensure_unique_identity(institutional_id, email)
        user = User(
            institutional_id=institutional_id,
            full_name=data.full_name,
            email=email,
            password_hash=hash_password(data.password),
            role=self._enum_value(data.role),
            department=data.department,
            account_status="active",
        )
        self.db.add(user)
        self.db.flush()
        self.audit.append(actor, "user.created", {
            "user_id": user.id,
            "institutional_id": institutional_id,
            "role": user.role,
        })
        return user

    def create_admin(self, institutional_id: str, full_name: str, email: str,
                     password: str, department: str) -> User:
        institutional_id = institutional_id.upper()
        email = email.lower()
        self._ensure_unique_identity(institutional_id, email)
        user = User(
            institutional_id=institutional_id,
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="it_admin",
            department=department,
            account_status="active",
        )
        self.db.add(user)
        self.db.flush()
        self.audit.append("cli", "user.created", {
            "user_id": user.id,
            "institutional_id": institutional_id,
            "role": "it_admin",
        })
        return user

    def authenticate(self, institutional_id: str, password: str) -> User:
        user = self.db.scalars(select(User).where(
            User.institutional_id == institutional_id.upper())).first()
        if user is None or not verify_password(password, user.password_hash):
            raise Module1Error("invalid credentials", 401)
        if user.account_status != "active":
            raise Module1Error("account is not active", 403)
        return user

    def list_users(self, search: str | None = None, role: str | None = None,
                   account_status: str | None = None) -> list[User]:
        query = select(User)
        if search:
            pattern = f"%{search}%"
            query = query.where(or_(
                User.full_name.ilike(pattern),
                User.institutional_id.ilike(pattern),
            ))
        if role:
            query = query.where(User.role == role)
        if account_status:
            query = query.where(User.account_status == account_status)
        return list(self.db.scalars(query.order_by(User.id)))

    def get_user(self, user_id: int) -> User:
        return self._get_user(user_id)

    def update_user(self, user_id: int, data: UserUpdate, actor: str) -> User:
        user = self._get_user(user_id)
        updates = data.model_dump(exclude_unset=True)
        if "email" in updates and updates["email"] is not None:
            updates["email"] = updates["email"].lower()
            self._ensure_unique_identity(
                user.institutional_id, updates["email"], exclude_user_id=user.id)
        if "role" in updates:
            updates["role"] = self._enum_value(updates["role"])
        for field, value in updates.items():
            setattr(user, field, value)
        self.db.flush()
        self.audit.append(actor, "user.updated", {
            "user_id": user.id, "fields": sorted(updates),
        })
        return user

    def set_user_status(self, user_id: int, data: UserStatusUpdate,
                        actor: str) -> User:
        user = self._get_user(user_id)
        user.account_status = self._enum_value(data.account_status)
        self.db.flush()
        self.audit.append(actor, "user.status_changed", {
            "user_id": user.id, "account_status": user.account_status,
        })
        return user

    def create_registration(self, data: RegistrationCreate) -> RegistrationRequest:
        institutional_id = data.institutional_id.upper()
        email = data.email.lower()
        self._ensure_unique_identity(institutional_id, email)
        existing_request = self.db.scalars(select(RegistrationRequest).where(or_(
            RegistrationRequest.institutional_id == institutional_id,
            RegistrationRequest.email == email,
        ))).first()
        if existing_request:
            raise Module1Error("registration request already exists", 409)

        roster = self.db.scalars(select(RosterEntry).where(
            RosterEntry.institutional_id == institutional_id)).first()
        if roster and (
            roster.full_name.casefold() != data.full_name.casefold()
            or roster.email.lower() != email
            or roster.institutional_role != self._enum_value(data.requested_role)
            or roster.department.casefold() != data.department.casefold()
        ):
            raise Module1Error("registration details do not match institutional roster", 422)

        request = RegistrationRequest(
            institutional_id=institutional_id,
            full_name=data.full_name,
            email=email,
            requested_role=self._enum_value(data.requested_role),
            department=data.department,
            password_hash=hash_password(data.password),
            registration_status="pending",
        )
        self.db.add(request)
        self.db.flush()
        self.audit.append("self", "registration.submitted", {
            "request_id": request.id, "institutional_id": institutional_id,
        })
        return request

    def list_registrations(self, status: str | None = None) -> list[RegistrationRequest]:
        query = select(RegistrationRequest)
        if status:
            query = query.where(RegistrationRequest.registration_status == status)
        return list(self.db.scalars(query.order_by(RegistrationRequest.id.desc())))

    def approve_registration(self, request_id: int, actor: str) -> User:
        request = self.db.get(RegistrationRequest, request_id)
        if request is None:
            raise Module1Error("registration request not found", 404)
        if request.registration_status != "pending":
            raise Module1Error("registration request is no longer pending", 409)
        self._ensure_unique_identity(request.institutional_id, request.email)
        user = User(
            institutional_id=request.institutional_id,
            full_name=request.full_name,
            email=request.email,
            password_hash=request.password_hash,
            role=request.requested_role,
            department=request.department,
            account_status="active",
        )
        self.db.add(user)
        self.db.flush()
        request.registration_status = "approved"
        request.reviewed_at = utcnow()
        request.reviewed_by = actor
        request.user_id = user.id
        self.audit.append(actor, "registration.approved", {
            "request_id": request.id, "user_id": user.id,
        })
        return user

    def reject_registration(self, request_id: int, data: RegistrationReject,
                            actor: str) -> RegistrationRequest:
        request = self.db.get(RegistrationRequest, request_id)
        if request is None:
            raise Module1Error("registration request not found", 404)
        if request.registration_status != "pending":
            raise Module1Error("registration request is no longer pending", 409)
        request.registration_status = "rejected"
        request.reviewed_at = utcnow()
        request.reviewed_by = actor
        request.rejection_reason = data.reason
        self.audit.append(actor, "registration.rejected", {
            "request_id": request.id, "reason": data.reason,
        })
        return request

    def create_device(self, data: DeviceCreate, actor: str) -> Device:
        self._get_user(data.user_id)
        if self.db.scalars(select(Device).where(
                Device.device_identifier == data.device_identifier)).first():
            raise Module1Error("device identifier already exists", 409)
        device = Device(
            user_id=data.user_id,
            device_identifier=data.device_identifier,
            device_name=data.device_name,
            mac_address=data.mac_address,
            device_type=data.device_type,
            registration_status="registered",
        )
        self.db.add(device)
        self.db.flush()
        self.audit.append(actor, "device.created", {"device_id": device.id})
        return device

    def list_devices(self, user_id: int | None = None) -> list[Device]:
        query = select(Device)
        if user_id is not None:
            query = query.where(Device.user_id == user_id)
        return list(self.db.scalars(query.order_by(Device.id)))

    def get_device(self, device_id: int) -> Device:
        return self._get_device(device_id)

    def update_device(self, device_id: int, data: DeviceUpdate, actor: str) -> Device:
        device = self._get_device(device_id)
        updates = data.model_dump(exclude_unset=True)
        if "registration_status" in updates:
            updates["registration_status"] = self._enum_value(
                updates["registration_status"])
        for field, value in updates.items():
            setattr(device, field, value)
        self.db.flush()
        self.audit.append(actor, "device.updated", {
            "device_id": device.id, "fields": sorted(updates),
        })
        return device

    def create_session(self, data: SessionCreate, actor: str) -> NetSession:
        user = self._get_user(data.user_id)
        if data.device_id is not None:
            device = self._get_device(data.device_id)
            if device.user_id != user.id:
                raise Module1Error("device does not belong to user", 422)
        if self.db.scalars(select(NetSession).where(
                NetSession.session_id == data.acct_session_id)).first():
            raise Module1Error("session identifier already exists", 409)
        session = NetSession(
            session_id=data.acct_session_id,
            user_id=user.id,
            device_id=data.device_id,
            started_at=data.start_time or utcnow(),
            access_method=data.access_type,
            status="active",
            ip=data.ip_address,
        )
        self.db.add(session)
        self.db.flush()
        if data.ip_address:
            parsed = ip_address(data.ip_address)
            self.db.add(IPAssignment(
                session_id=session.id,
                ip_address=data.ip_address,
                address_family=f"IPv{parsed.version}",
                assignment_status="assigned",
            ))
        self.audit.append(actor, "session.created", {
            "session_id": session.id, "user_id": user.id,
        })
        return session

    def list_sessions(self, active_only: bool = False) -> list[NetSession]:
        query = select(NetSession)
        if active_only:
            query = query.where(NetSession.status == "active")
        return list(self.db.scalars(query.order_by(NetSession.started_at.desc())))

    def get_session(self, session_id: int) -> NetSession:
        return self._get_session(session_id)

    def create_ip_assignment(self, data: IPAssignmentCreate, actor: str) -> IPAssignment:
        session = self._get_session(data.session_id)
        parsed = ip_address(data.ip_address)
        assignment = IPAssignment(
            session_id=session.id,
            ip_address=data.ip_address,
            address_family=f"IPv{parsed.version}",
            assignment_status="assigned",
        )
        session.ip = data.ip_address
        self.db.add(assignment)
        self.db.flush()
        self.audit.append(actor, "ip_assignment.created", {
            "assignment_id": assignment.id, "session_id": session.id,
        })
        return assignment

    def list_ip_assignments(self, session_id: int | None = None) -> list[IPAssignment]:
        query = select(IPAssignment)
        if session_id is not None:
            query = query.where(IPAssignment.session_id == session_id)
        return list(self.db.scalars(query.order_by(IPAssignment.assigned_at.desc())))

    def release_ip_assignment(self, assignment_id: int, actor: str) -> IPAssignment:
        assignment = self.db.get(IPAssignment, assignment_id)
        if assignment is None:
            raise Module1Error("IP assignment not found", 404)
        if assignment.assignment_status == "released":
            return assignment
        assignment.assignment_status = "released"
        assignment.released_at = utcnow()
        self.audit.append(actor, "ip_assignment.released", {
            "assignment_id": assignment.id,
        })
        return assignment

    def dashboard_stats(self) -> dict[str, int]:
        def count(column, value=None):
            query = select(func.count()).select_from(column.class_)
            if value is not None:
                query = query.where(column == value)
            return int(self.db.scalar(query) or 0)

        return {
            "total_users": count(User.id),
            "student_count": count(User.role, "student"),
            "faculty_count": count(User.role, "faculty"),
            "guest_count": count(User.role, "guest"),
            "active_accounts": count(User.account_status, "active"),
            "registered_devices": count(Device.registration_status, "registered"),
            "active_sessions": count(NetSession.status, "active"),
            "pending_registrations": count(
                RegistrationRequest.registration_status, "pending"),
        }

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_actor, get_db, require_admin
from app.core.auth import AuthActor, create_access_token
from app.schemas.module1 import (
    DashboardStats, DeviceCreate, DeviceRead, DeviceUpdate, IPAssignmentCreate,
    IPAssignmentRead, LoginRequest, RegistrationCreate, RegistrationRead,
    RegistrationReject, SessionCreate, SessionRead, TokenResponse, UserCreate,
    UserRead, UserStatusUpdate, UserUpdate,
)
from app.services.module1 import Module1Error, Module1Service

router = APIRouter(prefix="/api")


def service(db: Session = Depends(get_db)) -> Module1Service:
    return Module1Service(db)


@router.post("/auth/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    try:
        user = Module1Service(db).authenticate(
            data.institutional_id, data.password)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return TokenResponse(
        access_token=create_access_token(AuthActor(user.institutional_id, user.role)))


@router.get("/auth/me")
def me(actor: AuthActor = Depends(get_current_actor)):
    return {"institutional_id": actor.institutional_id, "role": actor.role}


@router.post("/users/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_user(data: UserCreate, db: Session = Depends(get_db)):
    try:
        return Module1Service(db).create_user(data)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/users", response_model=list[UserRead], dependencies=[Depends(require_admin)])
def list_users(search: str | None = None, role: str | None = None,
               account_status: str | None = None,
               db: Session = Depends(get_db)):
    return Module1Service(db).list_users(search, role, account_status)


@router.get("/users/{user_id}", response_model=UserRead,
            dependencies=[Depends(require_admin)])
def get_user(user_id: int, db: Session = Depends(get_db)):
    try:
        return Module1Service(db).get_user(user_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.put("/users/{user_id}", response_model=UserRead,
            dependencies=[Depends(require_admin)])
def update_user(user_id: int, data: UserUpdate,
                actor: AuthActor = Depends(get_current_actor),
                db: Session = Depends(get_db)):
    try:
        return Module1Service(db).update_user(user_id, data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.patch("/users/{user_id}/status", response_model=UserRead,
              dependencies=[Depends(require_admin)])
def update_user_status(user_id: int, data: UserStatusUpdate,
                       actor: AuthActor = Depends(get_current_actor),
                       db: Session = Depends(get_db)):
    try:
        return Module1Service(db).set_user_status(
            user_id, data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/registrations", response_model=RegistrationRead,
             status_code=status.HTTP_201_CREATED)
def create_registration(data: RegistrationCreate, db: Session = Depends(get_db)):
    try:
        return Module1Service(db).create_registration(data)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/registrations", response_model=list[RegistrationRead],
            dependencies=[Depends(require_admin)])
def list_registrations(status_filter: str | None = Query(default=None, alias="status"),
                       db: Session = Depends(get_db)):
    return Module1Service(db).list_registrations(status_filter)


@router.patch("/registrations/{request_id}/approve", response_model=UserRead,
              dependencies=[Depends(require_admin)])
def approve_registration(request_id: int,
                        actor: AuthActor = Depends(get_current_actor),
                        db: Session = Depends(get_db)):
    try:
        return Module1Service(db).approve_registration(
            request_id, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.patch("/registrations/{request_id}/reject", response_model=RegistrationRead,
              dependencies=[Depends(require_admin)])
def reject_registration(request_id: int, data: RegistrationReject,
                        actor: AuthActor = Depends(get_current_actor),
                        db: Session = Depends(get_db)):
    try:
        return Module1Service(db).reject_registration(
            request_id, data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/devices", response_model=DeviceRead,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_admin)])
def create_device(data: DeviceCreate,
                  actor: AuthActor = Depends(get_current_actor),
                  db: Session = Depends(get_db)):
    try:
        return Module1Service(db).create_device(data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/devices", response_model=list[DeviceRead],
            dependencies=[Depends(require_admin)])
def list_devices(user_id: int | None = None, db: Session = Depends(get_db)):
    return Module1Service(db).list_devices(user_id)


@router.get("/devices/{device_id}", response_model=DeviceRead,
            dependencies=[Depends(require_admin)])
def get_device(device_id: int, db: Session = Depends(get_db)):
    try:
        return Module1Service(db).get_device(device_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.put("/devices/{device_id}", response_model=DeviceRead,
            dependencies=[Depends(require_admin)])
def update_device(device_id: int, data: DeviceUpdate,
                  actor: AuthActor = Depends(get_current_actor),
                  db: Session = Depends(get_db)):
    try:
        return Module1Service(db).update_device(
            device_id, data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/sessions", response_model=SessionRead,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_admin)])
def create_session(data: SessionCreate,
                   actor: AuthActor = Depends(get_current_actor),
                   db: Session = Depends(get_db)):
    try:
        return Module1Service(db).create_session(data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/sessions", response_model=list[SessionRead],
            dependencies=[Depends(require_admin)])
def list_sessions(db: Session = Depends(get_db)):
    return Module1Service(db).list_sessions()


@router.get("/sessions/active", response_model=list[SessionRead],
            dependencies=[Depends(require_admin)])
def list_active_sessions(db: Session = Depends(get_db)):
    return Module1Service(db).list_sessions(active_only=True)


@router.get("/sessions/{session_id}", response_model=SessionRead,
            dependencies=[Depends(require_admin)])
def get_session(session_id: int, db: Session = Depends(get_db)):
    try:
        return Module1Service(db).get_session(session_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/ip-assignments", response_model=IPAssignmentRead,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_admin)])
def create_ip_assignment(data: IPAssignmentCreate,
                         actor: AuthActor = Depends(get_current_actor),
                         db: Session = Depends(get_db)):
    try:
        return Module1Service(db).create_ip_assignment(
            data, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/ip-assignments", response_model=list[IPAssignmentRead],
            dependencies=[Depends(require_admin)])
def list_ip_assignments(session_id: int | None = None,
                        db: Session = Depends(get_db)):
    return Module1Service(db).list_ip_assignments(session_id)


@router.patch("/ip-assignments/{assignment_id}/release",
              response_model=IPAssignmentRead,
              dependencies=[Depends(require_admin)])
def release_ip_assignment(assignment_id: int,
                          actor: AuthActor = Depends(get_current_actor),
                          db: Session = Depends(get_db)):
    try:
        return Module1Service(db).release_ip_assignment(
            assignment_id, actor.institutional_id)
    except Module1Error as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/dashboard/stats", response_model=DashboardStats,
            dependencies=[Depends(require_admin)])
def dashboard_stats(db: Session = Depends(get_db)):
    return Module1Service(db).dashboard_stats()

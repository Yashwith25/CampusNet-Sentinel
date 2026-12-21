import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("CNS_DATABASE_URL", "sqlite://")
os.environ.setdefault("CNS_LAB_SUBNETS", "10.77.0.0/16")
os.environ.setdefault("CNS_AUTH_SECRET", "test-api-secret")

from app.api.deps import get_db
from app.main import app
from app.services.module1 import Module1Service


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def admin_token(client, db):
    Module1Service(db).create_admin(
        "ADM-001", "API Admin", "admin@campus.local",
        "AdminPassword1", "IT")
    db.commit()
    response = client.post("/api/auth/login", json={
        "institutional_id": "ADM-001", "password": "AdminPassword1",
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def test_auth_and_role_based_access(client, db):
    assert client.get("/api/users").status_code == 401
    token = admin_token(client, db)
    assert client.get("/api/users", headers={
        "Authorization": f"Bearer {token}",
    }).status_code == 200

    created = client.post("/api/users/register", json={
        "institutional_id": "STU-900",
        "full_name": "Student User",
        "email": "student@campus.local",
        "password": "StudentPass1",
        "role": "student",
        "department": "Computer Science",
    })
    assert created.status_code == 201
    login = client.post("/api/auth/login", json={
        "institutional_id": "STU-900", "password": "StudentPass1",
    })
    assert login.status_code == 200
    assert client.get("/api/users", headers={
        "Authorization": f"Bearer {login.json()['access_token']}",
    }).status_code == 403


def test_registration_approval_device_session_and_ip_workflow(client, db):
    token = admin_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    request = client.post("/api/registrations", json={
        "institutional_id": "FAC-200",
        "full_name": "Faculty Member",
        "email": "faculty@campus.local",
        "password": "FacultyPass1",
        "requested_role": "faculty",
        "department": "Physics",
    })
    assert request.status_code == 201
    request_id = request.json()["id"]

    approved = client.patch(
        f"/api/registrations/{request_id}/approve", headers=headers)
    assert approved.status_code == 200
    user_id = approved.json()["id"]

    device = client.post("/api/devices", headers=headers, json={
        "user_id": user_id,
        "device_identifier": "FAC-LAPTOP-01",
        "device_name": "Faculty Laptop",
        "mac_address": "00:11:22:33:44:55",
        "device_type": "laptop",
    })
    assert device.status_code == 201
    device_id = device.json()["id"]

    session = client.post("/api/sessions", headers=headers, json={
        "user_id": user_id,
        "device_id": device_id,
        "acct_session_id": "ACCT-200",
        "access_type": "wifi",
        "ip_address": "10.77.1.20",
    })
    assert session.status_code == 201
    session_id = session.json()["id"]
    assert session.json()["ip_address"] == "10.77.1.20"

    assignment = client.post("/api/ip-assignments", headers=headers, json={
        "session_id": session_id,
        "ip_address": "2001:db8::20",
    })
    assert assignment.status_code == 201
    assert assignment.json()["address_family"] == "IPv6"

    stats = client.get("/api/dashboard/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["faculty_count"] == 1
    assert stats.json()["registered_devices"] == 1
    assert stats.json()["active_sessions"] == 1


def test_duplicate_registration_and_invalid_ip(client, db):
    payload = {
        "institutional_id": "STU-901",
        "full_name": "Duplicate Student",
        "email": "duplicate@campus.local",
        "password": "StudentPass1",
        "role": "student",
        "department": "Mathematics",
    }
    assert client.post("/api/users/register", json=payload).status_code == 201
    assert client.post("/api/users/register", json=payload).status_code == 409

    token = admin_token(client, db)
    invalid = client.post("/api/ip-assignments", headers={
        "Authorization": f"Bearer {token}",
    }, json={
        "session_id": 1,
        "ip_address": "not-an-ip",
    })
    assert invalid.status_code == 422

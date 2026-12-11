from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.session import get_db
from app.main import app as asgi_app
from app.models.enums import UserRole
from app.models.user import User

app = asgi_app.app


class FakeQuery:
    def __init__(self, value):
        self.value = value

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.value


class FakeDatabase:
    def __init__(self, user):
        self.user = user
        self.committed = False

    def query(self, model):
        return FakeQuery(self.user)

    def commit(self):
        self.committed = True


@pytest.fixture
def password_client():
    now = datetime.now(timezone.utc)
    user = User(
        id=987654321,
        name="Password Test User",
        email="password-test@example.com",
        phone=None,
        password_hash=get_password_hash("CurrentPassword123"),
        role=UserRole.DONOR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db = FakeDatabase(user)
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(asgi_app), user, db
    finally:
        app.dependency_overrides.clear()


def _token(user):
    return create_access_token(user.id)


def test_change_password_replaces_old_password_and_revokes_old_token(password_client):
    client, user, db = password_client
    old_token = _token(user)

    response = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {old_token}"},
        json={
            "current_password": "CurrentPassword123",
            "new_password": "NewSecurePassword456",
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["message"] == "Password changed successfully"
    assert result["access_token"]
    assert "current_password" not in result
    assert "new_password" not in result
    assert "password_hash" not in result
    assert db.committed
    assert user.password_changed_at is not None
    assert user.id == 987654321
    assert user.email == "password-test@example.com"
    assert verify_password("NewSecurePassword456", user.password_hash)
    assert not verify_password("CurrentPassword123", user.password_hash)

    old_login = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "CurrentPassword123"},
    )
    new_login = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "NewSecurePassword456"},
    )
    assert old_login.status_code == 401
    assert new_login.status_code == 200

    old_session = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    new_session = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {result['access_token']}"},
    )
    assert old_session.status_code == 401
    assert new_session.status_code == 200


def test_change_password_rejects_incorrect_current_password(password_client):
    client, user, db = password_client

    response = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {_token(user)}"},
        json={
            "current_password": "IncorrectPassword123",
            "new_password": "NewSecurePassword456",
        },
    )

    assert response.status_code == 400
    assert not db.committed
    assert verify_password("CurrentPassword123", user.password_hash)


def test_change_password_rejects_new_password_under_12_characters(password_client):
    client, user, db = password_client

    response = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {_token(user)}"},
        json={"current_password": "CurrentPassword123", "new_password": "short"},
    )

    assert response.status_code == 400
    assert not db.committed
    assert verify_password("CurrentPassword123", user.password_hash)


def test_change_password_requires_authentication():
    response = TestClient(asgi_app).post(
        "/api/auth/change-password",
        json={
            "current_password": "CurrentPassword123",
            "new_password": "NewSecurePassword456",
        },
    )

    assert response.status_code == 401

from fastapi.testclient import TestClient

from app.main import app
import pytest
from bootstrap_admin import provision_administrator
from app.models.user import User
from app.models.enums import UserRole
from app.core.security import verify_password, get_password_hash
from app.api.routes.admin import _final_admin_change_reason
from app.api.routes.admin import (
    _ADMIN_ACCESS_ADVISORY_LOCK_KEY,
    _lock_admin_access_changes,
    delete_user,
    update_user,
    UserUpdate,
)
from app.models.admin_audit import AdminAuditLog
from fastapi import HTTPException
from starlette.requests import Request


client = TestClient(app)


def test_admin_endpoint_requires_authentication():
    response = client.get("/api/admin/summary")
    assert response.status_code == 401


def test_admin_endpoint_rejects_invalid_jwt():
    response = client.get(
        "/api/admin/summary",
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert response.status_code == 401


def test_public_registration_rejects_admin_role():
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Unauthorized Admin",
            "email": "unauthorized-admin@example.com",
            "phone": "+923001234567",
            "password": "SafePassword123",
            "role": "ADMIN",
        },
    )
    assert response.status_code == 403


def test_public_registration_rejects_hospital_role():
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Unauthorized Hospital",
            "email": "unauthorized-hospital@example.com",
            "phone": "+923001234568",
            "password": "SafePassword123",
            "role": "HOSPITAL",
        },
    )
    assert response.status_code == 403


class _FakeQuery:
    def __init__(self, value):
        self.value = value

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.value


class _FakeDb:
    def __init__(self, existing_admin, existing_by_email):
        self.existing_admin = existing_admin
        self.existing_by_email = existing_by_email
        self.query_count = 0
        self.committed = False

    def query(self, model):
        self.query_count += 1
        if self.query_count == 1:
            return _FakeQuery(self.existing_admin)
        return _FakeQuery(self.existing_by_email)

    def commit(self):
        self.committed = True


def test_bootstrap_requires_explicit_confirmation_to_rotate_seeded_admin():
    seeded = User(
        id=1,
        name="System Admin",
        email="admin@bloodnet.pk",
        password_hash="old-demo-placeholder",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db = _FakeDb(seeded, seeded)

    with pytest.raises(SystemExit, match="ROTATE_EXISTING_ADMIN"):
        provision_administrator(
            db,
            "admin@bloodnet.pk",
            "SecureProductionPassword123",
            "Initial Administrator",
        )


def test_bootstrap_rotates_seeded_admin_in_place():
    seeded = User(
        id=1,
        name="System Admin",
        email="admin@bloodnet.pk",
        password_hash="old-demo-placeholder",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db = _FakeDb(seeded, seeded)

    action = provision_administrator(
        db,
        "admin@bloodnet.pk",
        "SecureProductionPassword123",
        "Production Administrator",
        "ROTATE_EXISTING_ADMIN",
    )

    assert action == "rotated"
    assert db.committed
    assert seeded.id == 1
    assert seeded.email == "admin@bloodnet.pk"
    assert seeded.role == UserRole.ADMIN
    assert seeded.is_active is True


def test_only_active_administrator_cannot_be_demoted():
    target = User(
        id=1,
        name="Only Admin",
        email="only-admin@example.com",
        password_hash=get_password_hash("UniquePassword123"),
        role=UserRole.ADMIN,
        is_active=True,
    )

    reason = _final_admin_change_reason(
        target,
        {"role": UserRole.REQUESTER},
        active_admin_count=1,
    )

    assert reason == "Cannot demote the final active administrator"


def test_administrator_can_be_demoted_when_another_is_active():
    target = User(
        id=1,
        name="Second Admin",
        email="second-admin@example.com",
        password_hash=get_password_hash("UniquePassword123"),
        role=UserRole.ADMIN,
        is_active=True,
    )

    reason = _final_admin_change_reason(
        target,
        {"role": UserRole.REQUESTER},
        active_admin_count=2,
    )

    assert reason is None


def test_only_active_administrator_cannot_be_suspended():
    target = User(
        id=1,
        name="Only Admin",
        email="only-admin@example.com",
        password_hash=get_password_hash("UniquePassword123"),
        role=UserRole.ADMIN,
        is_active=True,
    )

    reason = _final_admin_change_reason(
        target,
        {"is_active": False},
        active_admin_count=1,
    )

    assert reason == "Cannot suspend the final active administrator"


def test_ordinary_user_cannot_access_admin_summary():
    login = client.post(
        "/api/auth/login",
        json={
            "email": "usman.donor@bloodnet.pk",
            "password": "Hackathon@123",
        },
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    response = client.get(
        "/api/admin/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_rotated_password_rejects_old_shared_demo_password():
    old_password_hash = get_password_hash("SecureProductionPassword123")

    assert verify_password("SecureProductionPassword123", old_password_hash)
    assert not verify_password("Hackathon@123", old_password_hash)


def test_future_seed_admin_is_inactive_and_not_demo_password():
    from pathlib import Path

    seed = Path("seed.sql").read_text(encoding="utf-8")
    admin_section = seed.split("INSERT INTO users", 1)[1].split("\n    ),", 1)[0]

    assert "admin@bloodnet.pk" in admin_section
    assert "gen_random_uuid()" in admin_section
    assert "FALSE" in admin_section
    assert "Hackathon@123" not in admin_section


class _RecordingQuery:
    def __init__(self, db, result, event_name="row_lock"):
        self.db = db
        self.result = result
        self.event_name = event_name

    def filter(self, *args, **kwargs):
        return self

    def with_for_update(self):
        self.db.events.append((self.event_name, None))
        return self

    def first(self):
        return self.result

    def all(self):
        return self.result

    def count(self):
        return len(self.result)


class _RecordingAdminDb:
    def __init__(self, target, active_admins):
        self.target = target
        self.active_admins = active_admins
        self.events = []
        self.query_index = 0
        self.audit_entries = []
        self.persisted_audit_entries = []
        self.pending_changes = ["unrelated pending change"]
        self.executed_sql = []

    def execute(self, statement, params):
        self.executed_sql.append(str(statement))
        self.events.append(("advisory_lock", params["lock_key"]))

    def query(self, model):
        self.query_index += 1
        if self.query_index == 2:
            return _RecordingQuery(self, self.active_admins, "active_admin_row_lock")
        return _RecordingQuery(self, self.target)

    def add(self, item):
        self.events.append(("audit_add", None))
        self.audit_entries.append(item)

    def flush(self):
        pass

    def commit(self):
        self.events.append(("commit", None))
        self.persisted_audit_entries.extend(self.audit_entries)
        self.pending_changes.clear()

    def rollback(self):
        self.events.append(("rollback", None))
        self.audit_entries.clear()
        self.pending_changes.clear()

    def refresh(self, item):
        pass

    def delete(self, item):
        self.events.append(("delete", None))


def _admin_request(method="PATCH", path="/api/admin/users/1"):
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": [],
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


def _admin_user(user_id, email):
    return User(
        id=user_id,
        name="Admin",
        email=email,
        password_hash="not-used",
        role=UserRole.ADMIN,
        is_active=True,
    )


def test_advisory_lock_precedes_target_and_admin_row_locks():
    target = _admin_user(1, "first-admin@example.com")
    other_admin = _admin_user(2, "second-admin@example.com")
    db = _RecordingAdminDb(target, [target, other_admin])
    admin = _admin_user(99, "operator@example.com")

    update_user(
        1,
        UserUpdate(role=UserRole.REQUESTER),
        _admin_request(),
        db,
        admin,
    )

    lock_positions = [
        index
        for index, (event, _) in enumerate(db.events)
        if event in {"advisory_lock", "row_lock", "active_admin_row_lock"}
    ]
    assert db.events[lock_positions[0]] == (
        "advisory_lock",
        _ADMIN_ACCESS_ADVISORY_LOCK_KEY,
    )
    assert "pg_advisory_xact_lock" in db.executed_sql[0]
    assert lock_positions == sorted(lock_positions)


def test_delete_and_update_share_the_same_advisory_lock_first():
    target_for_update = _admin_user(1, "first-admin@example.com")
    other_for_update = _admin_user(2, "second-admin@example.com")
    update_db = _RecordingAdminDb(target_for_update, [target_for_update, other_for_update])
    operator = _admin_user(99, "operator@example.com")

    update_user(
        1,
        UserUpdate(is_active=False),
        _admin_request(),
        update_db,
        operator,
    )

    target_for_delete = _admin_user(1, "first-admin@example.com")
    other_for_delete = _admin_user(2, "second-admin@example.com")
    delete_db = _RecordingAdminDb(target_for_delete, [target_for_delete, other_for_delete])
    delete_user(
        1,
        _admin_request("DELETE", "/api/admin/users/1"),
        delete_db,
        operator,
    )

    assert update_db.events[0] == ("advisory_lock", _ADMIN_ACCESS_ADVISORY_LOCK_KEY)
    assert delete_db.events[0] == ("advisory_lock", _ADMIN_ACCESS_ADVISORY_LOCK_KEY)


def test_rejected_final_admin_change_rolls_back_before_audit_commit():
    target = _admin_user(1, "only-admin@example.com")
    db = _RecordingAdminDb(target, [target])
    operator = target

    with pytest.raises(HTTPException) as exc_info:
        update_user(
            target.id,
            UserUpdate(role=UserRole.REQUESTER),
            _admin_request(),
            db,
            operator,
        )

    assert exc_info.value.status_code == 409
    rollback_index = db.events.index(("rollback", None))
    audit_index = db.events.index(("audit_add", None))
    commit_index = db.events.index(("commit", None))
    assert rollback_index < audit_index < commit_index
    assert db.pending_changes == []
    assert len(db.persisted_audit_entries) == 1
    audit = db.persisted_audit_entries[0]
    assert isinstance(audit, AdminAuditLog)
    assert audit.action == "REJECT_DEMOTE"


def test_all_admin_routes_use_require_admin():
    from app.core.dependencies import require_admin
    from app.api.routes.admin import router as admin_router

    admin_routes = [
        route
        for route in admin_router.routes
        if getattr(route, "path", "").startswith("/api/admin/")
    ]
    assert admin_routes
    for route in admin_routes:
        assert any(
            dependency.call is require_admin
            for dependency in route.dependant.dependencies
        ), route.path

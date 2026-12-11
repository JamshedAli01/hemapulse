import getpass
import os

from app.db.session import SessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.enums import UserRole


def provision_administrator(db, email: str, password: str, name: str, confirmation: str = "") -> str:
    if not email or not password or len(password) < 12:
        raise SystemExit("A valid email and a password of at least 12 characters are required")

    existing_admin = (
        db.query(User)
        .filter(User.role == UserRole.ADMIN, User.is_active == True)
        .first()
    )
    existing = db.query(User).filter(User.email == email).first()

    if existing_admin:
        if existing is None or existing.id != existing_admin.id:
            raise SystemExit(
                "Bootstrap refused: an active administrator already exists. "
                "Use the existing administrator's email to explicitly rotate it."
            )
        if confirmation != "ROTATE_EXISTING_ADMIN":
            raise SystemExit(
                "Bootstrap refused: rotating an existing active administrator requires "
                "ADMIN_BOOTSTRAP_CONFIRM=ROTATE_EXISTING_ADMIN"
            )

        existing.name = name or existing.name
        existing.password_hash = get_password_hash(password)
        existing.is_active = True
        db.commit()
        return "rotated"

    if existing:
        existing.role = UserRole.ADMIN
        existing.name = name or existing.name
        existing.password_hash = get_password_hash(password)
        existing.is_active = True
    else:
        existing = User(
            name=name,
            email=email,
            password_hash=get_password_hash(password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(existing)
    db.commit()
    return "provisioned"


def main() -> None:
    email = (os.getenv("ADMIN_BOOTSTRAP_EMAIL") or "").strip().lower()
    password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD")
    name = (os.getenv("ADMIN_BOOTSTRAP_NAME") or "Initial Administrator").strip()
    confirmation = os.getenv("ADMIN_BOOTSTRAP_CONFIRM", "").strip()

    if not email:
        email = input("Bootstrap administrator email: ").strip().lower()
    if not password:
        password = getpass.getpass("Bootstrap administrator password: ")

    if not email or not password or len(password) < 12:
        raise SystemExit("A valid email and a password of at least 12 characters are required")

    db = SessionLocal()
    try:
        action = provision_administrator(db, email, password, name, confirmation)
        print(f"Administrator credential {action} for {email}")
        print("Remove ADMIN_BOOTSTRAP_* values after bootstrap.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

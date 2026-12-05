
from getpass import getpass

from app.database import SessionLocal
from app.models.entities import User
from app.core.security import hash_password


def main():
    if SessionLocal is None:
        raise SystemExit("Database is not configured.")

    database_name = SessionLocal.kw["bind"].url.database
    if database_name != "appzeon_db":
        raise SystemExit(f"Safety stop: unexpected database {database_name}")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.email == "sobiyam25@gmail.com",
            User.role == "developer"
        ).first()

        if user is None:
            raise SystemExit("Developer account not found. No changes made.")

        if not user.is_active:
            raise SystemExit("Developer account is inactive. No changes made.")

        print("Resetting password for:", user.email)

        new_password = getpass("Enter new Developer password: ")
        confirm_password = getpass("Confirm new Developer password: ")

        if not 8 <= len(new_password) <= 128:
            raise SystemExit("Password must contain 8–128 characters.")

        if new_password != confirm_password:
            raise SystemExit("Passwords do not match. No changes made.")

        user.password_hash = hash_password(new_password)
        db.commit()

        print("\nSUCCESS: Developer password reset.")
        print("Email:", user.email)
        print("Role:", user.role)
        print("Admin and Project Manager accounts were not changed.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()


from getpass import getpass

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models.entities import User
from app.core.security import hash_password


def main():
    if SessionLocal is None:
        raise SystemExit("ERROR: Database is not configured.")

    database_name = SessionLocal.kw["bind"].url.database

    if database_name != "appzeon_db":
        raise SystemExit(
            f"SAFETY STOP: Expected appzeon_db, found {database_name}"
        )

    print("\n========== CREATE APPZEON ADMIN ==========")

    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip().lower()

    password = getpass("Create Admin password: ")
    confirm = getpass("Confirm Admin password: ")

    if not 2 <= len(full_name) <= 100:
        raise SystemExit("Name must contain 2–100 characters.")

    if "@" not in email:
        raise SystemExit("Enter a valid email address.")

    if not 8 <= len(password) <= 128:
        raise SystemExit("Password must contain 8–128 characters.")

    if password != confirm:
        raise SystemExit("Passwords do not match.")

    db = SessionLocal()

    try:
        existing = db.query(User).filter(
            User.email == email
        ).first()

        if existing:
            raise SystemExit(
                "An account with this email already exists. No changes made."
            )

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()
        db.refresh(admin)

        print("\nSUCCESS: Admin account created.")
        print("Name:", admin.full_name)
        print("Email:", admin.email)
        print("Role:", admin.role)
        print("Active:", admin.is_active)
        print("Developer account remains unchanged.")

    except IntegrityError:
        db.rollback()
        print("ERROR: Email already exists. No changes made.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()

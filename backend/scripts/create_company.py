"""Local operator-only company onboarding; run from backend with runtime URL."""
from getpass import getpass

from fastapi import HTTPException
from pydantic import ValidationError

from app.database import SessionLocal
from app.routes.auth import provision_company
from app.schemas.auth import RegisterRequest


def main():
    if SessionLocal is None:
        raise SystemExit("Configure the restricted Taskora runtime DATABASE_URL first.")
    print("Taskora operator: create a workspace and its first administrator.")
    company_name = input("Company name: ").strip()
    company_slug = input("Workspace code (lowercase, hyphens allowed): ").strip().lower()
    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip()
    password = getpass("Temporary admin password: ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    try:
        data = RegisterRequest(company_name=company_name, company_slug=company_slug,
                               full_name=full_name, email=email, password=password)
    except ValidationError:
        raise SystemExit("Invalid company, workspace code, name, email or password (8–128 characters).")
    try:
        with SessionLocal() as db:
            result = provision_company(data, db)
    except HTTPException as exc:
        raise SystemExit(str(exc.detail))
    print(f"Created workspace {result.user.company_slug}; admin {result.user.email}.")
    print("Provide credentials securely. The admin should use their email and password to sign in.")


if __name__ == "__main__":
    main()

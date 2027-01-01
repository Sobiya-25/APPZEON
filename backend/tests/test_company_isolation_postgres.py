"""Integration tests; writes NEW test workspaces to a disposable PostgreSQL DB.

Never point these tests at a production database. Set TASKORA_TEST_DATABASE_URL
to the restricted runtime login of a migrated, isolated staging database.
"""
import os
from datetime import date, timedelta
from uuid import uuid4

import pytest

if os.getenv("TASKORA_TEST_ALLOW_WRITES") != "disposable-staging-only":
    pytest.skip("Explicit disposable staging opt-in required", allow_module_level=True)
url = os.environ.get("TASKORA_TEST_DATABASE_URL")
if not url:
    pytest.skip("Provide an isolated PostgreSQL runtime URL", allow_module_level=True)
os.environ["DATABASE_URL"] = url
os.environ["TASKORA_ALLOW_COMPANY_SIGNUP"] = "true"
os.environ["APPZEON_SECRET_KEY"] = uuid4().hex + uuid4().hex

from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import configure_mappers
from app.main import app
from app.database import Base, SessionLocal
from app.core.security import create_access_token
from app.models.entities import Project, User
from app.models.business_operations import hiring
from app.tenancy import TENANT_TABLES, bind_company


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def ids(items):
    return {item["id"] for item in items}


@pytest.fixture(scope="module")
def setup():
    client = TestClient(app)
    ok(client.get("/health"))
    suffix = uuid4().hex[:10]
    email = f"admin-{suffix}@example.com"
    def company(label):
        slug = f"test-{label.lower()}-{suffix}"
        password = f"Test-{label}-{uuid4().hex}"
        auth = ok(client.post("/api/auth/register", json={
            "company_name": f"Test Company {label}", "company_slug": slug,
            "full_name": f"Admin {label}", "email": email, "password": password,
        }), 201)
        assert auth["user"]["role"] == "admin"
        members = {}
        for role in ("project_manager", "developer", "hr"):
            member_email = f"{role}-{suffix}@example.com"
            member_password = f"Test-{uuid4().hex}"
            member = ok(client.post("/api/admin/users", headers=headers(auth["access_token"]), json={
                "full_name": f"{role} {label}", "email": member_email,
                "password": member_password, "role": role,
            }), 201)
            signed_in = ok(client.post("/api/auth/login", json={
                "company_slug": slug, "email": member_email, "password": member_password,
            }))
            member["token"] = signed_in["access_token"]
            members[role] = member
        project = ok(client.post("/api/projects/", headers=headers(auth["access_token"]), json={
            "name": f"Private Project {label}", "manager_id": members["project_manager"]["id"],
        }), 201)
        assert project["manager_name"] == f"project_manager {label}"
        task = ok(client.post("/api/tasks/", headers=headers(members["project_manager"]["token"]), json={
            "project_id": project["id"], "title": f"Private task {label}",
            "assigned_to": members["developer"]["id"],
        }), 201)
        hr = ok(client.post("/api/hr/hiring", headers=headers(auth["access_token"]), json={
            "title": f"Private hiring {label}", "department": "Engineering",
            "positions": 1, "skills": "Python", "experience": "Junior", "project_id": project["id"],
        }), 201)
        customer = ok(client.post("/api/clients/", headers=headers(auth["access_token"]), json={
            "name": f"Private client {label}",
        }), 201)
        day = date.today() - timedelta(days=1)
        invoice = ok(client.post("/api/finance/invoices", headers=headers(auth["access_token"]), json={
            "request_id": str(uuid4()), "client_id": customer["id"], "issuer_name": f"Company {label}",
            "description": "Private test invoice", "invoice_date": day.isoformat(),
            "due_date": (day + timedelta(days=30)).isoformat(), "currency": "INR", "amount": "100.00",
        }), 201)
        return {
            "slug": slug, "password": password, "email": email, "auth": auth,
            "members": members, "project": project, "task": task, "hiring": hr,
            "client": customer, "invoice": invoice,
        }
    return client, company("A"), company("B")


def test_all_tables_and_model_constraints(setup):
    configure_mappers()
    assert set(Base.metadata.tables) == set(TENANT_TABLES) | {"companies"}
    with SessionLocal() as db:
        for table in TENANT_TABLES:
            assert "company_id" in Base.metadata.tables[table].c
            assert db.execute(text(f'SELECT count(*) FROM public."{table}"')).scalar_one() == 0
        assert db.execute(text("SELECT count(*) FROM public.companies")).scalar_one() >= 2
        # Explicit application tenant context must never change within one request.
        bind_company(db, setup[1]["auth"]["user"]["company_id"])
        assert len(db.scalars(select(User)).all()) == 4
        db.commit()
        assert len(db.scalars(select(User)).all()) == 4
        with pytest.raises(RuntimeError):
            bind_company(db, setup[2]["auth"]["user"]["company_id"])
    # New session (including reused pool connection) has no tenant.
    with SessionLocal() as db:
        assert db.scalars(select(User)).all() == []
        assert db.execute(select(hiring)).all() == []


def test_api_two_way_isolation(setup):
    client, a, b = setup
    for own, other in ((a, b), (b, a)):
        h = headers(own["auth"]["access_token"])
        other_id = other["auth"]["user"]["id"]
        assert other_id not in ids(ok(client.get("/api/admin/users", headers=h)))
        pm_list = ok(client.get("/api/admin/users?role=project_manager&is_active=true&limit=100", headers=h))
        assert ids(pm_list) == {own["members"]["project_manager"]["id"]}
        assert ids(ok(client.get("/api/projects/", headers=h))) == {own["project"]["id"]}
        assert client.get(f'/api/projects/{other["project"]["id"]}', headers=h).status_code == 404
        assert client.patch(f'/api/projects/{other["project"]["id"]}', headers=h, json={"name":"Should fail"}).status_code == 404
        assert client.delete(f'/api/projects/{other["project"]["id"]}', headers=h).status_code == 404
        assert client.patch(f"/api/admin/users/{other_id}", headers=h, json={"full_name":"Should fail"}).status_code == 404
        assert client.post("/api/projects/", headers=h, json={
            "name": "Invalid foreign PM", "manager_id": other["members"]["project_manager"]["id"],
        }).status_code == 422
        assert client.patch(f'/api/projects/{own["project"]["id"]}', headers=h, json={
            "manager_id": other["members"]["project_manager"]["id"],
        }).status_code == 422
        assert client.get(f'/api/tasks/{other["task"]["id"]}', headers=h).status_code in (403,404)
        assert client.get(f'/api/tasks/{other["task"]["id"]}/attachments', headers=h).status_code in (403,404)
        assert client.get(f'/api/tasks/{other["task"]["id"]}/comments', headers=h).status_code in (403,404)
        assert client.get(f'/api/clients/{other["client"]["id"]}', headers=h).status_code == 404
        assert ids(ok(client.get("/api/clients/", headers=h))["items"]) == {own["client"]["id"]}
        assert ids(ok(client.get("/api/hr/workspace", headers=h))["hiring"]["items"]) == {own["hiring"]["id"]}
        assert ids(ok(client.get("/api/finance/invoices", headers=h))["items"]) == {own["invoice"]["id"]}
        assert client.get(f'/api/finance/invoices/{other["invoice"]["id"]}', headers=h).status_code == 404
        pm = headers(own["members"]["project_manager"]["token"])
        assert client.post("/api/tasks/", headers=pm, json={
            "project_id": own["project"]["id"], "title": "Cross-company assignment",
            "assigned_to": other["members"]["developer"]["id"],
        }).status_code in (403,404,422)
        for role in ("project_manager", "developer", "hr"):
            role_h = headers(own["members"][role]["token"])
            assert client.get("/api/admin/users", headers=role_h).status_code == 403
            assert client.get(f'/api/projects/{other["project"]["id"]}', headers=role_h).status_code in (403,404)
        assert client.post("/api/auth/login", json={
            "company_slug": other["slug"], "email": own["email"], "password": own["password"],
        }).status_code == 401
        # Validly signed token with mismatched user and company must still fail.
        mismatched = create_access_token(own["auth"]["user"]["id"], "admin", 0, other["auth"]["user"]["company_id"])
        assert client.get("/api/auth/me", headers=headers(mismatched)).status_code == 401


def test_database_rejects_foreign_company_and_foreign_relationship(setup):
    _, a, b = setup
    ca = a["auth"]["user"]["company_id"]
    cb = b["auth"]["user"]["company_id"]
    with SessionLocal() as db:
        bind_company(db, ca)
        with pytest.raises(DBAPIError):
            db.execute(text("UPDATE users SET company_id = :b WHERE id = :id"), {
                "b": cb, "id": a["auth"]["user"]["id"],
            })
        db.rollback()
        # Core SQL ignores ORM filtering, so this tests the database itself.
        db.add(Project(name="Cross-company FK", manager_id=b["members"]["project_manager"]["id"],
                       created_by=a["auth"]["user"]["id"]))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        assert db.execute(text("SELECT id FROM projects WHERE id = :id"), {"id": b["project"]["id"]}).first() is None


def test_email_login_and_ambiguous_existing_accounts(setup, monkeypatch):
    client, a, b = setup
    # The original fixture intentionally uses one email in two companies.
    # Generic login must not choose a company silently or reveal its name.
    ambiguous = client.post("/api/auth/login", json={"email": a["email"], "password": a["password"]})
    assert ambiguous.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": f"{uuid4().hex}@example.com", "password": a["password"]})
    assert unknown.status_code == 401 and unknown.json() == ambiguous.json()
    for own, other in ((a, b), (b, a)):
        explicit = ok(client.post("/api/auth/login", json={
            "company_slug": own["slug"], "email": own["email"], "password": own["password"],
        }))
        assert explicit["user"]["company_id"] == own["auth"]["user"]["company_id"]
        unique_slug = f"unique-{uuid4().hex[:12]}"
        unique_admin = ok(client.post("/api/auth/register", json={
            "company_name": "Email Login Test", "company_slug": unique_slug,
            "full_name": "Unique Admin", "email": f"{unique_slug}@example.com",
            "password": "Unique-Test-password",
        }), 201)
        admin_login = ok(client.post("/api/auth/login", json={
            "email": f"{unique_slug}@example.com", "password": "Unique-Test-password",
        }))
        assert admin_login["user"]["company_id"] == unique_admin["user"]["company_id"]
        for role in ("project_manager", "developer", "hr"):
            email = f"{role}-{uuid4().hex[:12]}@example.com"
            password = f"Test-{uuid4().hex}"
            member = ok(client.post("/api/admin/users", headers=headers(unique_admin["access_token"]), json={
                "full_name": f"Unique {role}", "email": email, "password": password, "role": role,
            }), 201)
            logged_in = ok(client.post("/api/auth/login", json={"email": email, "password": password}))
            assert logged_in["user"]["company_id"] == unique_admin["user"]["company_id"]
            assert logged_in["user"]["id"] == member["id"] and logged_in["user"]["role"] == role
            assert client.post("/api/auth/login", json={"email": email, "password": "wrong-password"}).status_code == 401
            assert client.post("/api/auth/login", json={
                "email": email, "password": password, "company_slug": other["slug"],
            }).status_code == 401
            assert client.get(f'/api/projects/{other["project"]["id"]}', headers=headers(logged_in["access_token"])).status_code in (403, 404)
    with SessionLocal() as db:
        with pytest.raises(DBAPIError):
            db.execute(text("SELECT * FROM taskora_auth_private.email_routes")).all()
        db.rollback()
        # The resolver grants no unscoped access to users.
        assert db.scalars(select(User)).all() == []
    monkeypatch.setenv("TASKORA_ALLOW_COMPANY_SIGNUP", "false")
    slug = f"closed-{uuid4().hex[:12]}"
    payload = {"company_name": "Closed signup", "company_slug": slug,
               "full_name": "New Admin", "email": f"{slug}@example.com", "password": "Test-strong-password"}
    assert client.post("/api/auth/register", json=payload).status_code == 403
    # Private operator provisioning is available even with public signup closed.
    from app.routes.auth import provision_company
    from app.schemas.auth import RegisterRequest
    with SessionLocal() as db:
        result = provision_company(RegisterRequest(**payload), db)
        assert result.user.company_slug == slug
    signed_in = ok(client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]}))
    assert signed_in["user"]["company_slug"] == slug and signed_in["user"]["role"] == "admin"


def test_safe_inactive_account_deletion(setup):
    client, a, b = setup
    suffix = uuid4().hex[:12]
    admin = ok(client.post("/api/auth/register", json={
        "company_name": "Deletion Test", "company_slug": f"delete-{suffix}",
        "full_name": "Delete Test Admin", "email": f"delete-admin-{suffix}@example.com",
        "password": f"Test-{uuid4().hex}",
    }), 201)
    h = headers(admin["access_token"])
    company_id = admin["user"]["company_id"]

    def add_member(label, role):
        email = f"{label}-{suffix}@example.com"
        password = f"Test-{uuid4().hex}"
        member = ok(client.post("/api/admin/users", headers=h, json={
            "full_name": label, "email": email, "password": password, "role": role,
        }), 201)
        return member, email, password

    unused, email, password = add_member("unused", "developer")
    uid = unused["id"]
    path = f"/api/admin/users/{uid}"
    token = ok(client.post("/api/auth/login", json={"email": email, "password": password}))["access_token"]
    # Role, company, active-account and self-delete guards.
    assert client.delete(path, headers=headers(token)).status_code == 403
    assert client.delete(path, headers=headers(a["auth"]["access_token"])).status_code == 404
    assert client.delete(f"/api/admin/users/{admin['user']['id']}", headers=h).status_code == 400
    assert client.delete(path, headers=h).status_code == 409
    ok(client.patch(path, headers=h, json={"is_active": False}))
    ok(client.delete(path, headers=h), 204)
    assert uid not in ids(ok(client.get("/api/admin/users", headers=h)))
    assert client.get("/api/auth/me", headers=headers(token)).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": password}).status_code == 401
    # Email routing trigger must remove the deleted account; it can be
    # registered again as a distinct account without breaking isolation.
    recreated = ok(client.post("/api/admin/users", headers=h, json={
        "full_name": "New user", "email": email, "password": password, "role": "developer",
    }), 201)
    assert recreated["id"] != uid
    assert ok(client.post("/api/auth/login", json={"email": email, "password": password}))["user"]["id"] == recreated["id"]

    # A PM with a project must remain in the historical record even inactive.
    pm, _, _ = add_member("linked-pm", "project_manager")
    project = ok(client.post("/api/projects/", headers=h, json={
        "name": "Preserved Project", "manager_id": pm["id"],
    }), 201)
    pm_path = f"/api/admin/users/{pm['id']}"
    ok(client.patch(pm_path, headers=h, json={"is_active": False}))
    assert client.delete(pm_path, headers=h).status_code == 409
    assert ok(client.get(f"/api/projects/{project['id']}", headers=h))["manager_id"] == pm["id"]

    # Populated profile data is protected even without assigned tasks.
    profile_user, _, _ = add_member("profile", "hr")
    from app.models.entities import EmployeeProfile
    with SessionLocal() as db:
        bind_company(db, company_id)
        profile = db.scalar(select(EmployeeProfile).where(EmployeeProfile.user_id == profile_user["id"]))
        profile.department = "Human Resources"
        db.commit()
    profile_path = f"/api/admin/users/{profile_user['id']}"
    ok(client.patch(profile_path, headers=h, json={"is_active": False}))
    assert client.delete(profile_path, headers=h).status_code == 409
    with SessionLocal() as db:
        bind_company(db, company_id)
        assert db.scalar(select(EmployeeProfile).where(EmployeeProfile.user_id == profile_user["id"])).department == "Human Resources"

    # Ensure the modeled guard covers every actual database FK to user IDs.
    from app.routes.admin import (
        _database_user_reference_keys, _user_history_reference_columns,
        _ACCOUNT_ONLY_REFERENCES,
    )
    with SessionLocal() as db:
        assert _database_user_reference_keys(db) - _ACCOUNT_ONLY_REFERENCES == set(_user_history_reference_columns())

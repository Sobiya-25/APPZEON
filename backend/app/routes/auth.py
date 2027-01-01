import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models.entities import EmployeeProfile
from app.models.entities import Company, User, new_id
from app.tenancy import bind_company
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

security = HTTPBearer(auto_error=False)
_DUMMY_PASSWORD_HASH = "00" * 16 + "$" + "00" * 32


def user_response(db: Session, user: User) -> UserResponse:
    company = db.get(Company, user.company_id)
    return UserResponse(
        id=user.id, full_name=user.full_name, email=user.email, role=user.role,
        company_id=user.company_id, company_name=company.name, company_slug=company.slug,
    )


def token_response(db: Session, user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.token_version, user.company_id),
        user=user_response(db, user),
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    # Registration opens a NEW workspace only. Joining an existing company
    # is done by its Admin using the existing team-member creation workflow.
    if os.getenv("TASKORA_ALLOW_COMPANY_SIGNUP", "false").lower() != "true":
        raise HTTPException(403, "Workspace registration is closed. Contact your administrator.")
    return provision_company(data, db)


def provision_company(data: RegisterRequest, db: Session) -> TokenResponse:
    """Trusted operator/controlled registration path; no public bypass."""
    name = data.company_name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Enter a company name.")
    if db.scalar(select(Company.id).where(Company.slug == data.company_slug)):
        raise HTTPException(409, "That workspace code is unavailable.")
    company = Company(id=new_id(), name=name, slug=data.company_slug)
    db.add(company)
    try:
        db.flush()
        bind_company(db, company.id)
        user = User(
            full_name=data.full_name.strip(), email=str(data.email).lower(),
            password_hash=hash_password(data.password), role="admin", is_active=True,
        )
        db.add(user)
        db.flush()
        db.add(EmployeeProfile(user_id=user.id))
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Unable to create workspace. Choose another workspace code.")
    return token_response(db, user)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    if data.company_slug is None:
        # A protected exact-match routing function returns only one company
        # ID, or NULL (no match / ambiguous). Users never set tenant context
        # based on client-provided IDs.
        company_id = db.scalar(text("SELECT public.taskora_company_for_email(:email)"), {"email": email})
    else:
        # Backwards-compatible explicit workspace login, useful if the same
        # email is used in two companies.
        company_id = db.scalar(select(Company.id).where(Company.slug == data.company_slug))

    if company_id is None:
        # Match normal password-verification work without revealing whether
        # the email is unknown or used in multiple workspaces.
        verify_password(data.password, _DUMMY_PASSWORD_HASH)
        raise HTTPException(401, "Invalid email or password. If needed, use your workspace code.")
    bind_company(db, company_id)
    user = db.scalar(select(User).where(User.email == email, User.company_id == company_id))
    if user is None or not verify_password(data.password, user.password_hash):
        if user is None:
            verify_password(data.password, _DUMMY_PASSWORD_HASH)
        raise HTTPException(401, "Invalid email or password. If needed, use your workspace code.")
    if not user.is_active:
        raise HTTPException(403, "This account has been deactivated.")
    return token_response(db, user)


from fastapi import Request as HRAccessRequest

def get_current_user(
    request: HRAccessRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> User:

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(
            credentials.credentials
        )

        user_id = payload.get("sub")
        company_id = payload.get("company_id")

        if not user_id or not company_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )

        company_id = str(UUID(company_id))

    except (JWTError, ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    bind_company(db, company_id)
    user = db.scalar(
        select(User).where(User.id == user_id, User.company_id == company_id)
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )

    if payload.get("ver") != user.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )


    if user.role == "hr":
        route = getattr(request.scope.get("route"), "path", "")

        allowed = {
            ("GET", "/api/auth/me"),
            ("POST", "/api/leave/apply"),
            ("GET", "/api/leave/my-requests"),
            ("POST", "/api/leave/application-draft"),
            ("GET", "/api/employee-profiles/me"),
            ("GET", "/api/employee-profiles/{user_id}/photo"),
            ("PUT", "/api/employee-profiles/{user_id}/photo"),
            ("DELETE", "/api/employee-profiles/{user_id}/photo"),
            ("GET", "/api/attendance/today"),
            ("GET", "/api/attendance/history"),
            ("GET", "/api/attendance/team"),
            ("POST", "/api/attendance/check-in"),
            ("POST", "/api/attendance/check-out"),
            ("GET", "/api/availability/calendar"),
            ("GET", "/api/meetings/"),
            ("GET", "/api/meetings/options"),
            ("GET", "/api/meetings/{meeting_id}"),
            ("POST", "/api/meetings/"),
            ("PATCH", "/api/meetings/{meeting_id}"),
            ("PATCH", "/api/meetings/{meeting_id}/status"),
            ("PATCH", "/api/meetings/{meeting_id}/rsvp"),
            ("GET", "/api/personal-todos/"),
            ("POST", "/api/personal-todos/"),
            ("GET", "/api/personal-todos/{todo_id}"),
            ("PATCH", "/api/personal-todos/{todo_id}"),
            ("DELETE", "/api/personal-todos/{todo_id}"),
            ("GET", "/api/notifications"),
            ("PATCH", "/api/notifications/read-all"),
            ("PATCH", "/api/notifications/{notification_id}/read"),
        }

        if not route.startswith("/api/hr/") and (
            request.method, route
        ) not in allowed:
            raise HTTPException(
                status_code=403,
                detail="This feature is not available to the HR role.",
            )

    return user


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return user_response(db, current_user)
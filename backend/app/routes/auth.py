from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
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
from app.models.entities import User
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


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=data.full_name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role="developer",
        is_active=True,
    )

    db.add(user)

    try:
        db.flush()

        # Automatically create the employee profile.
        db.add(EmployeeProfile(user_id=user.id))

        db.commit()
        db.refresh(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    token = create_access_token(
        user.id,
        user.role,
        user.token_version,
    )

    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if (
        user is None
        or not verify_password(
            data.password,
            user.password_hash,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    token = create_access_token(
        user.id,
        user.role,
        user.token_version,
    )

    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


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

        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalar(
        select(User).where(User.id == user_id)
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
):
    return UserResponse.model_validate(current_user)
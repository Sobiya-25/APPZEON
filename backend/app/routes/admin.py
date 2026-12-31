
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.core.security import hash_password
from app.database import get_db
from app.models.entities import EmployeeProfile
from app.models.entities import ActivityLog, User
from app.schemas.user import (
    UserCreateRequest,
    UserListResponse,
    UserUpdateRequest,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin User Management"],
)

VALID_ROLES = {"admin", "project_manager", "developer", "hr"}


@router.get("/users", response_model=list[UserListResponse])
def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    query = select(User)

    if search and search.strip():
        search_value = f"%{search.strip()}%"
        query = query.where(
            (User.full_name.ilike(search_value))
            | (User.email.ilike(search_value))
        )

    if role:
        if role not in VALID_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid role filter.",
            )
        query = query.where(User.role == role)

    if is_active is not None:
        query = query.where(User.is_active == is_active)

    query = (
        query.order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(query).all()


@router.post(
    "/users",
    response_model=UserListResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    data: UserCreateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    full_name = data.full_name.strip()
    email = str(data.email).lower()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Full name must contain at least two characters.",
        )

    if data.role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid user role.",
        )

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    new_user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
        is_active=True,
    )

    try:
        db.add(new_user)
        db.flush()

        # Automatically create the employee profile.
        db.add(EmployeeProfile(user_id=new_user.id))

        db.add(
            ActivityLog(
                user_id=current_admin.id,
                action="user_created",
                entity_type="user",
                entity_id=new_user.id,
                details=f"Admin created a {new_user.role} account.",
            )
        )

        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    return new_user


@router.patch(
    "/users/{user_id}",
    response_model=UserListResponse,
)
def update_user(
    user_id: str,
    data: UserUpdateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    target_user = db.get(User, user_id)

    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if not data.model_fields_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update.",
        )

    if not any(
        getattr(data, field) is not None
        for field in ("full_name", "role", "is_active")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one valid field to update.",
        )

    if data.full_name is not None:
        cleaned_name = data.full_name.strip()

        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Full name must contain at least two characters.",
            )

    if data.role is not None and data.role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid user role.",
        )

    # Prevent an Admin from disabling or demoting their own account.
    if target_user.id == current_admin.id:
        if data.is_active is False or (
            data.role is not None and data.role != "admin"
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate or demote your own Admin account.",
            )

    # Prevent removal of the last active Admin account.
    removing_active_admin = (
        target_user.role == "admin"
        and target_user.is_active
        and (
            data.is_active is False
            or (data.role is not None and data.role != "admin")
        )
    )

    if removing_active_admin:
        active_admin_count = db.scalar(
            select(func.count())
            .select_from(User)
            .where(
                User.role == "admin",
                User.is_active.is_(True),
            )
        )

        if active_admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove the last active Admin account.",
            )

    changes = []

    if data.full_name is not None:
        target_user.full_name = data.full_name.strip()
        changes.append("name updated")

    if data.role is not None:
        if data.role != target_user.role:
            target_user.can_conduct_interviews = False
        target_user.role = data.role
        changes.append(f"role set to {data.role}")

    if data.is_active is not None:
        target_user.is_active = data.is_active
        changes.append(
            "account activated" if data.is_active else "account deactivated"
        )

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No changes were provided.",
        )

    db.add(
        ActivityLog(
            user_id=current_admin.id,
            action="user_updated",
            entity_type="user",
            entity_id=target_user.id,
            details="; ".join(changes),
        )
    )

    try:
        db.commit()
        db.refresh(target_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update this user because of a database constraint.",
        )

    return target_user

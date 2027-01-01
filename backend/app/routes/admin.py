
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, literal, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.core.security import hash_password
from app.database import Base, get_db
from app.models.entities import EmployeeProfile, EmployeeProfilePhoto
from app.models.entities import ActivityLog, User
from app.models import business_operations as _business_operations  # register HR/finance metadata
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
        query.order_by(User.created_at.desc(), User.id.desc())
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


# Deactivation is the normal lifecycle operation for employees with history.
# Permanent deletion is deliberately restricted to unused inactive accounts.
# These two child rows contain only account setup/authentication data.
_ACCOUNT_ONLY_REFERENCES = {
    ("employee_profiles", "user_id"),
    ("password_resets", "user_id"),
}


def _user_history_reference_columns():
    """All modeled references to users.id (including composite tenant FKs)."""
    references = {}
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            if fk.column.table is not User.__table__ or fk.column.name != "id":
                continue
            key = (table.name, fk.parent.name)
            if key not in _ACCOUNT_ONLY_REFERENCES:
                references[key] = fk.parent
    return references


def _database_user_reference_keys(db: Session) -> set[tuple[str, str]]:
    """Fail closed if a new database FK has not been covered by this guard."""
    rows = db.execute(text("""
        SELECT ns.nspname, cl.relname, local_col.attname
        FROM pg_catalog.pg_constraint AS con
        JOIN pg_catalog.pg_class AS cl ON cl.oid = con.conrelid
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = cl.relnamespace
        CROSS JOIN LATERAL unnest(con.conkey, con.confkey) AS refs(local_num, foreign_num)
        JOIN pg_catalog.pg_attribute AS local_col
          ON local_col.attrelid = con.conrelid AND local_col.attnum = refs.local_num
        JOIN pg_catalog.pg_attribute AS foreign_col
          ON foreign_col.attrelid = con.confrelid AND foreign_col.attnum = refs.foreign_num
        WHERE con.contype = 'f' AND con.confrelid = 'public.users'::regclass
          AND foreign_col.attname = 'id'
    """)).all()
    return {(table if schema == "public" else f"{schema}.{table}", column)
            for schema, table, column in rows}


def _has_business_history(db: Session, target: User) -> bool:
    references = _user_history_reference_columns()
    if _database_user_reference_keys(db) - _ACCOUNT_ONLY_REFERENCES != set(references):
        raise HTTPException(
            409, "Account deletion is unavailable because the database relationships "
            "need to be verified. Keep the account inactive.",
        )
    # RLS still scopes every table. One SQL statement covers original FKs,
    # nullable audit/assignment links and new same-company foreign keys.
    checks = [
        select(literal(1)).select_from(column.table).where(
            column == target.id,
            column.table.c.company_id == target.company_id,
        ).exists()
        for column in references.values()
    ]
    if checks and db.scalar(select(or_(*checks))):
        return True

    # A newly created user gets a blank employee profile automatically.
    # Preserve populated profiles, uploaded photos and edited profile records.
    profile = db.scalar(
        select(EmployeeProfile).where(
            EmployeeProfile.user_id == target.id,
            EmployeeProfile.company_id == target.company_id,
        ).with_for_update()
    )
    if profile is None:
        return False
    if profile.version != 1 or profile.skills:
        return True
    ignored = {"id", "company_id", "user_id", "skills", "version", "created_at", "updated_at"}
    if any(
        getattr(profile, column.name) is not None
        for column in EmployeeProfile.__table__.columns
        if column.name not in ignored
    ):
        return True
    return bool(db.scalar(
        select(EmployeeProfilePhoto.profile_id).where(
            EmployeeProfilePhoto.company_id == target.company_id,
            EmployeeProfilePhoto.profile_id == profile.id,
        ).limit(1)
    ))


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    if user_id == current_admin.id:
        raise HTTPException(400, "You cannot delete your own Admin account.")

    # The lock prevents new immediate FK references to this user while we
    # inspect and remove it. Deferred foreign keys are checked at commit.
    target = db.scalar(select(User).where(
        User.id == user_id,
        User.company_id == current_admin.company_id,
    ).with_for_update())
    if target is None:
        raise HTTPException(404, "User not found.")
    if target.is_active:
        raise HTTPException(409, "Deactivate this account before deleting it.")

    # Always preserve at least one active company administrator. The caller
    # normally is one, but verify again before removing an inactive admin.
    if target.role == "admin":
        active_admin = db.scalar(select(User.id).where(
            User.company_id == target.company_id,
            User.role == "admin",
            User.is_active.is_(True),
            User.id != target.id,
        ).limit(1))
        if active_admin is None:
            raise HTTPException(409, "An active Admin account must remain.")

    if _has_business_history(db, target):
        raise HTTPException(
            409,
            "This account has linked work or employee history and cannot be permanently deleted. Keep it inactive to preserve those records.",
        )

    try:
        db.add(ActivityLog(
            user_id=current_admin.id,
            action="user_deleted",
            entity_type="user",
            entity_id=target.id,
            details=f"Admin permanently removed an unused inactive {target.role} account.",
        ))
        # The existing database cascades remove the blank profile/reset data;
        # the login routing trigger removes the old email mapping.
        db.delete(target)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The account has linked records. Keep it inactive instead.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

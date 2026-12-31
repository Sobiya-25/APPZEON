from datetime import datetime, timezone
from io import BytesIO

from PIL import Image, ImageOps
from typing import Literal

from fastapi import (
    APIRouter, Depends, File, HTTPException,
    Query, Response, UploadFile,
)
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.models.entities import (
    EmployeeProfile, EmployeeProfilePhoto, User,
)
from app.routes.auth import get_current_user
from app.schemas.employee_profile import (
    EmployeeDirectoryResponse,
    EmployeeProfileResponse,
    EmployeeProfileUpdate,
)


router = APIRouter(
    prefix="/api/employee-profiles",
    tags=["Employee Management"],
)


def require_admin(user):
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only Admin can manage employee profiles.",
        )


def profile_query():
    manager = aliased(User)

    return (
        select(
            User,
            EmployeeProfile,
            manager.full_name,
            select(EmployeeProfilePhoto.profile_id)
            .where(
                EmployeeProfilePhoto.profile_id == EmployeeProfile.id
            )
            .correlate(EmployeeProfile)
            .exists()
            .label("has_photo"),
        )
        .select_from(User)
        .outerjoin(
            EmployeeProfile,
            EmployeeProfile.user_id == User.id,
        )
        .outerjoin(
            manager,
            manager.id == EmployeeProfile.reporting_manager_id,
        )
    )


def serialize_profile(
    user, profile, manager_name, has_photo=False, include_private=False
):
    result = {
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "profile_created": profile is not None,
        "has_photo": bool(has_photo),
        "reporting_manager_name": manager_name,
        "skills": [],
    }

    if profile:
        result.update({
            "profile_id": profile.id,
            "employee_code": f"TSK-EMP-{profile.id:05d}",
            "department": profile.department,
            "designation": profile.designation,
            "phone": profile.phone,
            "joining_date": profile.joining_date,
            "employment_type": profile.employment_type,
            "employment_status": profile.employment_status,
            "work_mode": profile.work_mode,
            "work_location": profile.work_location,
            "qualification": profile.qualification,
            "experience_months": profile.experience_months,
            "skills": profile.skills or [],
            "reporting_manager_id": profile.reporting_manager_id,
            "version": profile.version,
            "created_at": profile.created_at,
            "updated_at": profile.updated_at,
        })

    if profile is not None and include_private:
        result.update({
            "emergency_contact_name": profile.emergency_contact_name,
            "emergency_contact_relationship": profile.emergency_contact_relationship,
            "emergency_contact_phone": profile.emergency_contact_phone,
        })

    return result


def read_employee(db, user_id):
    row = db.execute(
        profile_query().where(User.id == user_id)
    ).first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        )

    return serialize_profile(*row, include_private=True)


@router.get("/", response_model=EmployeeDirectoryResponse)
def list_employees(
    response: Response,
    search: str | None = Query(default=None, max_length=100),
    role: Literal["admin", "project_manager", "developer", "hr"] | None = None,
    include_inactive: bool = True,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    response.headers["Cache-Control"] = "no-store"

    conditions = []

    if role:
        conditions.append(User.role == role)

    if not include_inactive:
        conditions.append(User.is_active.is_(True))

    if search and search.strip():
        value = search.strip().lower()

        matches = [
            func.lower(User.full_name).contains(value, autoescape=True),
            func.lower(User.email).contains(value, autoescape=True),
            func.lower(EmployeeProfile.department).contains(value, autoescape=True),
            func.lower(EmployeeProfile.designation).contains(value, autoescape=True),
        ]

        if value.startswith("tsk-emp-"):
            number = value.removeprefix("tsk-emp-")

            if number.isdigit() and int(number) <= 2147483647:
                matches.append(EmployeeProfile.id == int(number))

        conditions.append(or_(*matches))

    total = db.scalar(
        select(func.count(User.id))
        .select_from(User)
        .outerjoin(EmployeeProfile, EmployeeProfile.user_id == User.id)
        .where(*conditions)
    ) or 0

    rows = db.execute(
        profile_query()
        .where(*conditions)
        .order_by(User.full_name, User.id)
        .offset(skip)
        .limit(limit)
    ).all()

    return {
        "items": [serialize_profile(*row) for row in rows],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/me", response_model=EmployeeProfileResponse)
def own_profile(
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"

    return read_employee(db, current_user.id)


@router.get("/{user_id}", response_model=EmployeeProfileResponse)
def employee_details(
    user_id: str,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    response.headers["Cache-Control"] = "no-store"

    return read_employee(db, user_id)


@router.post(
    "/{user_id}/initialize",
    response_model=EmployeeProfileResponse,
)
def initialize_profile(
    user_id: str,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    response.headers["Cache-Control"] = "no-store"

    user = db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        )

    profile = db.scalar(
        select(EmployeeProfile).where(
            EmployeeProfile.user_id == user_id
        )
    )

    if profile is None:
        db.add(EmployeeProfile(user_id=user_id))

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Profile initialization conflict. Please retry.",
        ) from exc

    return read_employee(db, user_id)


def validate_manager(db, user_id, manager_id):
    if manager_id is None:
        return

    manager = db.get(User, manager_id)

    if (
        manager is None
        or not manager.is_active
        or manager.role not in {"admin", "project_manager"}
    ):
        raise HTTPException(
            status_code=400,
            detail="Select an active Admin or Project Manager.",
        )

    seen = {user_id}
    cursor = manager_id

    while cursor is not None:
        if cursor in seen:
            raise HTTPException(
                status_code=400,
                detail="Circular reporting relationships are not allowed.",
            )

        seen.add(cursor)

        cursor = db.scalar(
            select(EmployeeProfile.reporting_manager_id)
            .where(EmployeeProfile.user_id == cursor)
        )


@router.patch(
    "/{user_id}",
    response_model=EmployeeProfileResponse,
)
def update_employee(
    user_id: str,
    data: EmployeeProfileUpdate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    response.headers["Cache-Control"] = "no-store"

    changes = data.model_dump(
        exclude_unset=True,
        exclude={"version"},
    )

    for field in [
        "department", "designation", "phone",
        "work_location", "qualification", "reporting_manager_id",
        "emergency_contact_name",
        "emergency_contact_relationship",
        "emergency_contact_phone",
    ]:
        if field in changes and isinstance(changes[field], str):
            changes[field] = changes[field].strip() or None

    if "reporting_manager_id" in changes:
        db.execute(
            select(func.pg_advisory_xact_lock(741932, 1))
        )

    profile = db.scalar(
        select(EmployeeProfile)
        .where(EmployeeProfile.user_id == user_id)
        .with_for_update()
    )

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Employee profile not initialized.",
        )

    if profile.version != data.version:
        raise HTTPException(
            status_code=409,
            detail="Employee profile changed. Refresh and retry.",
        )

    if "reporting_manager_id" in changes:
        validate_manager(
            db, user_id, changes["reporting_manager_id"]
        )

    if "skills" in changes and changes["skills"] is None:
        changes["skills"] = []

    if changes:
        for key, value in changes.items():
            setattr(profile, key, value)

        profile.version += 1
        profile.updated_at = datetime.now(timezone.utc)

        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()

            raise HTTPException(
                status_code=409,
                detail="Employee profile could not be updated.",
            ) from exc

    return read_employee(db, user_id)



MAX_PHOTO_BYTES = 2 * 1024 * 1024
MAX_PHOTO_PIXELS = 12_000_000
PHOTO_DIMENSIONS = (512, 512)


def require_photo_access(user_id, current_user):
    if (
        current_user.role != "admin"
        and current_user.id != user_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot access this employee photo.",
        )


def get_photo_profile_id(db, user_id, for_update=False):
    statement = select(EmployeeProfile.id).where(
        EmployeeProfile.user_id == user_id
    )

    if for_update:
        statement = statement.with_for_update()

    profile_id = db.scalar(statement)

    if profile_id is None:
        raise HTTPException(
            status_code=404,
            detail="Employee profile not initialized.",
        )

    return profile_id


def prepare_employee_photo(file):
    try:
        raw = file.file.read(MAX_PHOTO_BYTES + 1)
    finally:
        file.file.close()

    if not raw:
        raise HTTPException(
            status_code=400,
            detail="Select a non-empty image.",
        )

    if len(raw) > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Maximum photo size is 2 MiB.",
        )

    try:
        with Image.open(
            BytesIO(raw),
            formats=["JPEG", "PNG", "WEBP"],
        ) as image:

            if (
                image.width > 4000
                or image.height > 4000
                or image.width * image.height > MAX_PHOTO_PIXELS
            ):
                raise HTTPException(
                    status_code=413,
                    detail="Image dimensions are too large.",
                )

            if getattr(image, "n_frames", 1) != 1:
                raise HTTPException(
                    status_code=415,
                    detail="Animated images are not supported.",
                )

            image.load()

            oriented = ImageOps.exif_transpose(image)

            oriented.thumbnail(
                PHOTO_DIMENSIONS,
                Image.Resampling.LANCZOS,
            )

            rgba = oriented.convert("RGBA")

            # Create a clean image without source metadata.
            clean = Image.new(
                "RGB",
                rgba.size,
                (255, 255, 255),
            )

            clean.paste(
                rgba,
                (0, 0),
                rgba.getchannel("A"),
            )

            output = BytesIO()

            clean.save(
                output,
                format="JPEG",
                quality=85,
                optimize=True,
            )

            content = output.getvalue()

    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(
            status_code=415,
            detail="Invalid image. Upload a JPG, PNG or WebP file.",
        ) from exc

    if not content or len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Processed image exceeds the allowed limit.",
        )

    return content


def commit_photo_changes(db):
    try:
        db.commit()

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save employee photo changes.",
        ) from exc


@router.put("/{user_id}/photo")
def upload_employee_photo(
    user_id: str,
    response: Response,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_photo_access(user_id, current_user)

    content = prepare_employee_photo(file)

    profile_id = get_photo_profile_id(
        db,
        user_id,
        for_update=True,
    )

    photo = db.get(
        EmployeeProfilePhoto,
        profile_id,
    )

    now = datetime.now(timezone.utc)

    if photo is None:
        photo = EmployeeProfilePhoto(
            profile_id=profile_id,
            content=content,
            updated_at=now,
        )

        db.add(photo)

    else:
        photo.content = content
        photo.updated_at = now

    commit_photo_changes(db)

    response.headers["Cache-Control"] = "no-store"

    return {
        "message": "Employee photo saved successfully.",
        "has_photo": True,
        "updated_at": now,
    }


@router.get("/{user_id}/photo")
def view_employee_photo(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_photo_access(user_id, current_user)

    profile_id = get_photo_profile_id(
        db,
        user_id,
    )

    content = db.scalar(
        select(EmployeeProfilePhoto.content)
        .where(
            EmployeeProfilePhoto.profile_id == profile_id
        )
    )

    if content is None:
        raise HTTPException(
            status_code=404,
            detail="Employee photo not found.",
        )

    return Response(
        content=content,
        media_type="image/jpeg",
        headers={
            "Content-Disposition": 'inline; filename="profile-photo.jpg"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete(
    "/{user_id}/photo",
    status_code=204,
)
def delete_employee_photo(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_photo_access(user_id, current_user)

    profile_id = get_photo_profile_id(
        db,
        user_id,
        for_update=True,
    )

    photo = db.get(
        EmployeeProfilePhoto,
        profile_id,
    )

    if photo is not None:
        db.delete(photo)
        commit_photo_changes(db)

    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"},
    )

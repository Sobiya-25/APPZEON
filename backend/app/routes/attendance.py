from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    AttendanceRecord,
    LeaveRequest,
    Project,
    ProjectMember,
    User,
)
from app.routes.auth import get_current_user
from app.core.permissions import require_roles

require_attendance_viewer = require_roles("admin", "project_manager", "hr")
from app.schemas.attendance import AttendanceResponse


router = APIRouter(
    prefix="/api/attendance",
    tags=["Attendance"],
)

IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def utc_now():
    return datetime.now(timezone.utc)


def today_ist():
    return datetime.now(IST).date()


def lock_user(db: Session, user_id: str):
    active = db.scalar(
        select(User.is_active)
        .where(User.id == user_id)
        .with_for_update()
    )

    if not active:
        raise HTTPException(
            status_code=403,
            detail="User account is inactive.",
        )


def attendance_response(
    record: AttendanceRecord,
    employee_name: str | None = None,
) -> AttendanceResponse:

    worked_minutes = None

    if record.check_out_at is not None:
        worked_minutes = int(
            (
                record.check_out_at - record.check_in_at
            ).total_seconds() // 60
        )

    return AttendanceResponse(
        id=record.id,
        user_id=record.user_id,
        employee_name=employee_name,
        work_date=record.work_date,
        check_in_at=record.check_in_at,
        check_out_at=record.check_out_at,
        worked_minutes=worked_minutes,
        status=(
            "checked_out"
            if record.check_out_at is not None
            else "checked_in"
        ),
        created_at=record.created_at,
    )


@router.post(
    "/check-in",
    response_model=AttendanceResponse,
    status_code=201,
)
def check_in(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lock_user(db, current_user.id)

    now = utc_now()
    work_date = now.astimezone(IST).date()

    open_record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.user_id == current_user.id,
            AttendanceRecord.check_out_at.is_(None),
        )
    )

    if open_record:
        raise HTTPException(
            status_code=409,
            detail="Please punch out from your previous session first.",
        )

    existing_record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.user_id == current_user.id,
            AttendanceRecord.work_date == work_date,
        )
    )

    if existing_record:
        raise HTTPException(
            status_code=409,
            detail="Attendance has already been recorded today.",
        )

    approved_leave = db.scalar(
        select(LeaveRequest).where(
            LeaveRequest.user_id == current_user.id,
            LeaveRequest.status == "approved",
            LeaveRequest.start_date <= work_date,
            LeaveRequest.end_date >= work_date,
        )
    )

    if approved_leave:
        raise HTTPException(
            status_code=409,
            detail="You have approved leave for today.",
        )

    record = AttendanceRecord(
        user_id=current_user.id,
        work_date=work_date,
        check_in_at=now,
    )

    db.add(record)

    try:
        db.commit()
        db.refresh(record)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to create duplicate attendance records.",
        )

    return attendance_response(
        record,
        current_user.full_name,
    )


@router.post(
    "/check-out",
    response_model=AttendanceResponse,
)
def check_out(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lock_user(db, current_user.id)

    record = db.scalar(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.user_id == current_user.id,
            AttendanceRecord.check_out_at.is_(None),
        )
        .order_by(AttendanceRecord.check_in_at.desc())
        .with_for_update()
    )

    if record is None:
        raise HTTPException(
            status_code=409,
            detail="No active punch-in session found.",
        )

    record.check_out_at = utc_now()

    if record.check_out_at < record.check_in_at:
        raise HTTPException(
            status_code=409,
            detail="Invalid attendance time.",
        )

    db.commit()
    db.refresh(record)

    return attendance_response(
        record,
        current_user.full_name,
    )


@router.get(
    "/today",
    response_model=AttendanceResponse | None,
)
def get_today_attendance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.scalar(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.user_id == current_user.id,
            AttendanceRecord.check_out_at.is_(None),
        )
        .order_by(AttendanceRecord.check_in_at.desc())
    )

    if record is None:
        record = db.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.user_id == current_user.id,
                AttendanceRecord.work_date == today_ist(),
            )
        )

    if record is None:
        return None

    return attendance_response(
        record,
        current_user.full_name,
    )


@router.get(
    "/history",
    response_model=list[AttendanceResponse],
)
def get_attendance_history(
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if start_date and end_date and end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail="Invalid date range.",
        )

    query = select(AttendanceRecord).where(
        AttendanceRecord.user_id == current_user.id
    )

    if start_date:
        query = query.where(
            AttendanceRecord.work_date >= start_date
        )

    if end_date:
        query = query.where(
            AttendanceRecord.work_date <= end_date
        )

    records = db.scalars(
        query.order_by(
            AttendanceRecord.work_date.desc()
        ).offset(offset).limit(limit)
    ).all()

    return [
        attendance_response(record, current_user.full_name)
        for record in records
    ]


@router.get(
    "/team",
    response_model=list[AttendanceResponse],
)
def get_team_attendance(
    work_date: date | None = None,
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(require_attendance_viewer),
    db: Session = Depends(get_db),
):
    selected_date = work_date or today_ist()

    query = (
        select(AttendanceRecord, User.full_name)
        .join(User, User.id == AttendanceRecord.user_id)
        .where(
            AttendanceRecord.work_date == selected_date
        )
    )

    if current_user.role == "project_manager":

        team_member_ids = (
            select(ProjectMember.developer_id)
            .join(
                Project,
                Project.id == ProjectMember.project_id,
            )
            .where(
                Project.manager_id == current_user.id
            )
        )

        query = query.where(
            AttendanceRecord.user_id.in_(team_member_ids)
        )

    records = db.execute(
        query.order_by(
            User.full_name,
            AttendanceRecord.id,
        ).offset(offset).limit(limit)
    ).all()

    return [
        attendance_response(record, employee_name)
        for record, employee_name in records
    ]

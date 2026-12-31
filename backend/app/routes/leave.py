from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    AttendanceRecord,
    LeaveRequest,
    Notification,
    User,
)
from app.routes.auth import get_current_user
from app.core.permissions import require_admin
from app.routes.attendance import lock_user, today_ist, utc_now
from app.schemas.leave import (
    LeaveApplyRequest,
    LeaveDecisionRequest,
    LeaveDraftRequest,
    LeaveDraftResponse,
    LeaveApplicationDraftRequest,
    LeaveApplicationDraftResponse,
    LeaveResponse,
)
from app.services.ai_service import (
    AIServiceError,
    AIRateLimitError,
    generate_leave_draft,
    generate_leave_application_draft,
)


router = APIRouter(
    prefix="/api/leave",
    tags=["Leave Management"],
)


def leave_response(
    leave: LeaveRequest,
    employee_name: str | None = None,
) -> LeaveResponse:

    return LeaveResponse(
        id=leave.id,
        user_id=leave.user_id,
        employee_name=employee_name,
        leave_type=leave.leave_type,
        start_date=leave.start_date,
        end_date=leave.end_date,
        total_days=(
            leave.end_date - leave.start_date
        ).days + 1,
        reason=leave.reason,
        status=leave.status,
        reviewed_by=leave.reviewed_by,
        review_note=leave.review_note,
        reviewed_at=leave.reviewed_at,
        created_at=leave.created_at,
    )


def notify_admins(
    db: Session,
    sender_id: str,
    title: str,
    message: str,
):
    admin_ids = db.scalars(
        select(User.id).where(
            User.role == "admin",
            User.is_active.is_(True),
            User.id != sender_id,
        )
    ).all()

    for admin_id in admin_ids:
        db.add(
            Notification(
                recipient_id=admin_id,
                sender_id=sender_id,
                notification_type="announcement",
                title=title,
                message=message,
            )
        )


@router.post(
    "/apply",
    response_model=LeaveResponse,
    status_code=201,
)
def apply_leave(
    data: LeaveApplyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in (
        "developer",
        "project_manager",
        "hr",
    ):
        raise HTTPException(
            status_code=403,
            detail="Only employees and project managers can apply for leave.",
        )

    lock_user(db, current_user.id)

    if data.start_date < today_ist():
        raise HTTPException(
            status_code=400,
            detail="Leave cannot start in the past.",
        )

    existing_leave = db.scalar(
        select(LeaveRequest).where(
            LeaveRequest.user_id == current_user.id,
            LeaveRequest.status.in_(["pending", "approved"]),
            LeaveRequest.start_date <= data.end_date,
            LeaveRequest.end_date >= data.start_date,
        )
    )

    if existing_leave:
        raise HTTPException(
            status_code=409,
            detail="A leave request already exists for these dates.",
        )

    leave = LeaveRequest(
        user_id=current_user.id,
        leave_type=data.leave_type,
        start_date=data.start_date,
        end_date=data.end_date,
        reason=data.reason,
        status="pending",
    )

    db.add(leave)

    notify_admins(
        db=db,
        sender_id=current_user.id,
        title="New Leave Request",
        message=(
            f"{current_user.full_name} has submitted "
            f"a leave request from {data.start_date} "
            f"to {data.end_date}."
        ),
    )

    db.commit()
    db.refresh(leave)

    return leave_response(
        leave,
        current_user.full_name,
    )


@router.get(
    "/my-requests",
    response_model=list[LeaveResponse],
)
def get_my_leave_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    leaves = db.scalars(
        select(LeaveRequest)
        .where(
            LeaveRequest.user_id == current_user.id
        )
        .order_by(LeaveRequest.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return [
        leave_response(leave, current_user.full_name)
        for leave in leaves
    ]


@router.get(
    "/requests",
    response_model=list[LeaveResponse],
)
def get_all_leave_requests(
    leave_status: Literal[
        "pending",
        "approved",
        "rejected",
        "cancelled",
    ] | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = (
        select(LeaveRequest, User.full_name)
        .join(User, User.id == LeaveRequest.user_id)
    )

    if leave_status:
        query = query.where(
            LeaveRequest.status == leave_status
        )

    records = db.execute(
        query.order_by(
            LeaveRequest.created_at.desc()
        )
        .offset(offset)
        .limit(limit)
    ).all()

    return [
        leave_response(leave, employee_name)
        for leave, employee_name in records
    ]


@router.patch(
    "/{leave_id}/decision",
    response_model=LeaveResponse,
)
def review_leave(
    leave_id: str,
    data: LeaveDecisionRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    employee_id = db.scalar(
        select(LeaveRequest.user_id).where(
            LeaveRequest.id == leave_id
        )
    )

    if employee_id is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found.",
        )

    if employee_id == current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot review your own leave request.",
        )

    employee = db.scalar(
        select(User)
        .where(User.id == employee_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        )

    leave = db.scalar(
        select(LeaveRequest)
        .where(LeaveRequest.id == leave_id)
        .with_for_update()
    )

    if leave is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found.",
        )

    if leave.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Only pending leave requests can be reviewed.",
        )

    if data.status == "approved":

        if not employee.is_active:
            raise HTTPException(
                status_code=409,
                detail="Cannot approve leave for an inactive employee.",
            )

        attendance = db.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.user_id == leave.user_id,
                AttendanceRecord.work_date >= leave.start_date,
                AttendanceRecord.work_date <= leave.end_date,
            )
        )

        if attendance:
            raise HTTPException(
                status_code=409,
                detail="Attendance already exists for the requested leave dates.",
            )

        overlapping_leave = db.scalar(
            select(LeaveRequest).where(
                LeaveRequest.user_id == leave.user_id,
                LeaveRequest.id != leave.id,
                LeaveRequest.status == "approved",
                LeaveRequest.start_date <= leave.end_date,
                LeaveRequest.end_date >= leave.start_date,
            )
        )

        if overlapping_leave:
            raise HTTPException(
                status_code=409,
                detail="Another approved leave overlaps these dates.",
            )

    leave.status = data.status
    leave.reviewed_by = current_user.id
    leave.review_note = data.review_note
    leave.reviewed_at = utc_now()

    db.add(
        Notification(
            recipient_id=leave.user_id,
            sender_id=current_user.id,
            notification_type="announcement",
            title=f"Leave {data.status.title()}",
            message=(
                f"Your leave request from {leave.start_date} "
                f"to {leave.end_date} has been {data.status}."
            ),
        )
    )

    db.commit()
    db.refresh(leave)

    return leave_response(
        leave,
        employee.full_name,
    )


@router.patch(
    "/{leave_id}/cancel",
    response_model=LeaveResponse,
)
def cancel_leave(
    leave_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lock_user(db, current_user.id)

    leave = db.scalar(
        select(LeaveRequest)
        .where(
            LeaveRequest.id == leave_id,
            LeaveRequest.user_id == current_user.id,
        )
        .with_for_update()
    )

    if leave is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found.",
        )

    if leave.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Only pending leave requests can be cancelled.",
        )

    leave.status = "cancelled"

    notify_admins(
        db=db,
        sender_id=current_user.id,
        title="Leave Request Cancelled",
        message=(
            f"{current_user.full_name} cancelled "
            f"a leave request from {leave.start_date} "
            f"to {leave.end_date}."
        ),
    )

    db.commit()
    db.refresh(leave)

    return leave_response(
        leave,
        current_user.full_name,
    )


# ---------------------------------------------------------
# AI LEAVE DRAFT
# Admin only. Does not modify leave status.
# ---------------------------------------------------------

@router.post(
    "/{leave_id}/draft",
    response_model=LeaveDraftResponse,
)
def generate_ai_leave_draft(
    leave_id: str,
    data: LeaveDraftRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    record = db.execute(
        select(
            LeaveRequest.user_id,
            LeaveRequest.status,
        ).where(
            LeaveRequest.id == leave_id
        )
    ).one_or_none()

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found.",
        )

    employee_id, leave_status = record

    if employee_id == current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot review your own leave request.",
        )

    if leave_status != "pending":
        raise HTTPException(
            status_code=409,
            detail="AI drafts are available only for pending leave requests.",
        )

    # Release the read-only database transaction
    # before contacting the external AI provider.
    db.rollback()

    try:
        draft = generate_leave_draft(data.decision)

    except AIRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
        ) from exc

    except AIServiceError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return LeaveDraftResponse(
        decision=data.decision,
        draft=draft,
    )


# ---------------------------------------------------------
# AI LEAVE APPLICATION DRAFT
# Project Managers and Developers only.
# ---------------------------------------------------------

@router.post(
    "/application-draft",
    response_model=LeaveApplicationDraftResponse,
)
def create_leave_application_draft(
    data: LeaveApplicationDraftRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if (
        current_user.role not in {"developer", "project_manager", "hr"}
        or not current_user.is_active
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to generate leave applications.",
        )

    db.rollback()

    try:
        draft = generate_leave_application_draft(data.leave_type)

    except AIRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
        ) from exc

    except AIServiceError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return LeaveApplicationDraftResponse(
        leave_type=data.leave_type,
        draft=draft,
    )

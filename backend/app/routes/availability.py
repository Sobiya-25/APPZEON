from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db

from app.models.entities import (
    User,
    EmployeeProfile,
    Project,
    ProjectMember,
    AttendanceRecord,
    LeaveRequest,
    BusinessMeeting,
    MeetingParticipant,
)

from app.routes.auth import get_current_user
from app.models.business_operations import interviews
from app.schemas.availability import AvailabilityCalendarResponse


router = APIRouter(
    prefix="/api/availability",
    tags=["Employee Availability"],
)

IST = timezone(
    timedelta(hours=5, minutes=30)
)

ALLOWED_ROLES = {
    "admin",
    "project_manager",
    "developer",
    "hr",
}


def day_start(value: date) -> datetime:
    return datetime.combine(
        value,
        time.min,
        tzinfo=IST,
    )


def normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError(
            "Expected a timezone-aware database timestamp."
        )

    return value.astimezone(IST)


def merge_periods(periods):
    merged = []

    for start, end in sorted(periods):
        if merged and start <= merged[-1][1]:
            previous_start, previous_end = merged[-1]

            merged[-1] = (
                previous_start,
                max(previous_end, end),
            )
        else:
            merged.append((start, end))

    return [
        {
            "starts_at": start,
            "ends_at": end,
        }
        for start, end in merged
    ]


@router.get(
    "/calendar",
    response_model=AvailabilityCalendarResponse,
)
def availability_calendar(
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    slot_start: time | None = Query(default=None),
    slot_end: time | None = Query(default=None),

    search: str | None = Query(
        default=None,
        max_length=100,
    ),

    role: Literal[
        "admin",
        "project_manager",
        "developer",
        "hr",
    ] | None = Query(default=None),

    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),

    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"

    if current_user.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=403,
            detail="You do not have availability access.",
        )

    now = datetime.now(IST)
    today = now.date()

    start_date = start_date or today
    end_date = end_date or start_date

    if (
        start_date < date(2000, 1, 1)
        or end_date > date(2100, 12, 31)
    ):
        raise HTTPException(
            status_code=422,
            detail="Select dates between 2000 and 2100.",
        )

    if end_date < start_date:
        raise HTTPException(
            status_code=422,
            detail="End date must not be before start date.",
        )

    number_of_days = (end_date - start_date).days + 1

    if number_of_days > 31:
        raise HTTPException(
            status_code=422,
            detail="Select a maximum of 31 calendar days.",
        )

    if (slot_start is None) != (slot_end is None):
        raise HTTPException(
            status_code=422,
            detail="Provide both slot start and slot end.",
        )

    if slot_start is not None:
        if (
            slot_start.tzinfo is not None
            or slot_end.tzinfo is not None
        ):
            raise HTTPException(
                status_code=422,
                detail="Enter local IST time without an offset.",
            )

        if slot_end <= slot_start:
            raise HTTPException(
                status_code=422,
                detail="Slot end must be after slot start.",
            )

    # Restrict employee visibility at the database level.

    conditions = [
        User.is_active.is_(True),
        User.role.in_(ALLOWED_ROLES),
    ]

    if current_user.role in ("admin", "hr"):
        scope = "company"

    elif current_user.role == "project_manager":
        scope = "managed_team"

        managed_developers = (
            select(ProjectMember.developer_id)
            .join(
                Project,
                Project.id == ProjectMember.project_id,
            )
            .where(
                Project.manager_id == current_user.id
            )
        )

        conditions.append(
            or_(
                User.id == current_user.id,
                and_(
                    User.role == "developer",
                    User.id.in_(managed_developers),
                ),
            )
        )

    else:
        scope = "personal"

        conditions.append(
            User.id == current_user.id
        )

    if role:
        conditions.append(User.role == role)

    if search and search.strip():
        keyword = search.strip()

        conditions.append(
            or_(
                User.full_name.icontains(
                    keyword,
                    autoescape=True,
                ),
                EmployeeProfile.department.icontains(
                    keyword,
                    autoescape=True,
                ),
                EmployeeProfile.designation.icontains(
                    keyword,
                    autoescape=True,
                ),
            )
        )

    total_statement = (
        select(func.count(User.id))
        .select_from(User)
        .outerjoin(
            EmployeeProfile,
            EmployeeProfile.user_id == User.id,
        )
        .where(*conditions)
    )

    total = db.scalar(total_statement) or 0

    employee_statement = (
        select(
            User.id.label("user_id"),
            User.full_name,
            User.role,
            EmployeeProfile.department,
            EmployeeProfile.designation,
            EmployeeProfile.joining_date,
        )
        .select_from(User)
        .outerjoin(
            EmployeeProfile,
            EmployeeProfile.user_id == User.id,
        )
        .where(*conditions)
        .order_by(
            func.lower(User.full_name),
            User.id,
        )
        .offset(skip)
        .limit(limit)
    )

    employees = db.execute(
        employee_statement
    ).mappings().all()

    user_ids = [
        employee["user_id"]
        for employee in employees
    ]

    leave_by_user = defaultdict(list)
    meetings_by_user = defaultdict(list)
    attendance_by_date = {}

    period_start = day_start(start_date)

    period_end = day_start(
        end_date + timedelta(days=1)
    )

    if user_ids:

        # Do not retrieve leave reasons or medical information.

        leave_rows = db.execute(
            select(
                LeaveRequest.user_id,
                LeaveRequest.start_date,
                LeaveRequest.end_date,
                LeaveRequest.status,
            )
            .where(
                LeaveRequest.user_id.in_(user_ids),
                LeaveRequest.start_date <= end_date,
                LeaveRequest.end_date >= start_date,
                LeaveRequest.status.in_(
                    ["approved", "pending"]
                ),
            )
        ).all()

        for leave in leave_rows:
            leave_by_user[leave.user_id].append(leave)

        # Use only scheduling information, not meeting titles,
        # links, agendas or individual RSVP responses.

        meeting_rows = db.execute(
            select(
                MeetingParticipant.user_id,
                BusinessMeeting.starts_at,
                BusinessMeeting.ends_at,
            )
            .join(
                BusinessMeeting,
                BusinessMeeting.id
                == MeetingParticipant.meeting_id,
            )
            .where(
                MeetingParticipant.user_id.in_(user_ids),

                MeetingParticipant.rsvp_status
                != "declined",

                BusinessMeeting.status == "scheduled",

                BusinessMeeting.starts_at < period_end,
                BusinessMeeting.ends_at > period_start,
            )
        ).all()

        for meeting in meeting_rows:
            meetings_by_user[meeting.user_id].append(
                (
                    normalize_datetime(
                        meeting.starts_at
                    ),
                    normalize_datetime(
                        meeting.ends_at
                    ),
                )
            )

        interview_rows = db.execute(select(
            interviews.c.interviewer_id,
            interviews.c.starts_at,
            interviews.c.ends_at,
        ).where(
            interviews.c.interviewer_id.in_(user_ids),
            interviews.c.status == "scheduled",
            interviews.c.starts_at < period_end,
            interviews.c.ends_at > period_start,
        )).all()
        for interviewer_id, starts_at, ends_at in interview_rows:
            meetings_by_user[interviewer_id].append((
                normalize_datetime(starts_at), normalize_datetime(ends_at)
            ))

        # Attendance is factual recorded activity, separate
        # from planned availability.

        attendance_rows = db.execute(
            select(
                AttendanceRecord.user_id,
                AttendanceRecord.work_date,
                AttendanceRecord.check_out_at,
            )
            .where(
                AttendanceRecord.user_id.in_(user_ids),
                AttendanceRecord.work_date >= start_date,
                AttendanceRecord.work_date <= end_date,
            )
        ).all()

        for attendance in attendance_rows:
            attendance_by_date[
                (
                    attendance.user_id,
                    attendance.work_date,
                )
            ] = attendance

    result = []

    for employee in employees:
        user_id = employee["user_id"]
        daily_records = []

        for offset in range(number_of_days):
            current_date = (
                start_date + timedelta(days=offset)
            )

            start = day_start(current_date)

            end = day_start(
                current_date + timedelta(days=1)
            )

            selected_start = start
            selected_end = end

            if slot_start is not None:
                selected_start = datetime.combine(
                    current_date,
                    slot_start,
                    tzinfo=IST,
                )

                selected_end = datetime.combine(
                    current_date,
                    slot_end,
                    tzinfo=IST,
                )

            approved_leave = False
            pending_leave = False

            for leave in leave_by_user[user_id]:
                if (
                    leave.start_date
                    <= current_date
                    <= leave.end_date
                ):
                    if leave.status == "approved":
                        approved_leave = True

                    elif leave.status == "pending":
                        pending_leave = True

            busy_periods = []
            meeting_count = 0
            slot_conflict_count = 0

            for meeting_start, meeting_end in (
                meetings_by_user[user_id]
            ):
                if (
                    meeting_start < end
                    and meeting_end > start
                ):
                    meeting_count += 1

                    busy_periods.append(
                        (
                            max(meeting_start, start),
                            min(meeting_end, end),
                        )
                    )

                if (
                    meeting_start < selected_end
                    and meeting_end > selected_start
                ):
                    slot_conflict_count += 1

            joining_date = employee["joining_date"]

            if (
                joining_date is not None
                and current_date < joining_date
            ):
                availability_status = "not_joined"

            elif approved_leave:
                availability_status = "on_leave"

            elif slot_conflict_count > 0:
                availability_status = "meeting_conflict"

            elif pending_leave:
                availability_status = "pending_leave"

            else:
                availability_status = "available"

            attendance = attendance_by_date.get(
                (user_id, current_date)
            )

            if current_date > today:
                attendance_status = "future_date"

            elif attendance is None:
                attendance_status = "not_recorded"

            elif attendance.check_out_at is None:
                attendance_status = "checked_in"

            else:
                attendance_status = "checked_out"

            daily_records.append(
                {
                    "date": current_date,
                    "availability_status": availability_status,
                    "attendance_status": attendance_status,

                    "approved_leave": approved_leave,
                    "pending_leave": pending_leave,

                    "meeting_count": meeting_count,
                    "slot_conflict_count": slot_conflict_count,

                    "busy_periods": merge_periods(
                        busy_periods
                    ),
                }
            )

        result.append(
            {
                "user_id": user_id,
                "full_name": employee["full_name"],
                "role": employee["role"],

                "department": employee["department"],
                "designation": employee["designation"],

                "days": daily_records,
            }
        )

    return {
        "as_of": now,
        "timezone": "Asia/Kolkata",
        "scope": scope,

        "start_date": start_date,
        "end_date": end_date,

        "slot_start": slot_start,
        "slot_end": slot_end,

        "total": total,
        "skip": skip,
        "limit": limit,

        "employees": result,

        "notes": [
            "Available means no recorded scheduling conflict.",
            "Approved leave blocks the entire recorded leave day.",
            "Pending leave is informational and does not block scheduling.",
            "Pending and accepted scheduled invitations and assigned interviews reserve calendar time.",
            "Declined and cancelled meetings, and completed or cancelled interviews, do not block availability.",
            "Attendance is separate from planned availability.",
            "Missing attendance does not automatically mean absence.",
            "Working hours, weekends and holidays are not inferred.",
            "Historical dates use current records, not historical availability snapshots.",
            "Confidential leave reasons and meeting RSVP details are not exposed.",
        ],
    }

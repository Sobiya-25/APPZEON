from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    Project,
    Task,
    User,
    TaskSubmission,
    TaskTimeSession,
    DailyWorkReport,
    AttendanceRecord, LeaveRequest,
)
from app.routes.auth import get_current_user
from app.models.business_operations import hiring, candidates, interviews, onboarding, reports

router = APIRouter(tags=["Employee Performance"])

IST = timezone(timedelta(hours=5, minutes=30))

def percentage(numerator, denominator):
    if not denominator:
        return None

    return round(numerator * 100 / denominator, 2)

def task_metrics(today):
    return [
        func.count(Task.id).label("total_tasks"),

        func.count(Task.id).filter(
            Task.status == "pending"
        ).label("pending_tasks"),

        func.count(Task.id).filter(
            Task.status == "in_progress"
        ).label("in_progress_tasks"),

        func.count(Task.id).filter(
            Task.status == "in_review"
        ).label("in_review_tasks"),

        func.count(Task.id).filter(
            Task.status == "completed"
        ).label("completed_tasks"),

        func.count(Task.id).filter(
            Task.status == "completed",
            Task.admin_verification_status == "verified",
        ).label("verified_tasks"),

        func.count(Task.id).filter(
            Task.status == "completed",
            Task.admin_verification_status == "awaiting_verification",
        ).label("awaiting_verification_tasks"),

        func.count(Task.id).filter(
            Task.admin_verification_status == "changes_requested",
        ).label("changes_requested_tasks"),

        func.count(Task.id).filter(
            Task.due_date < today,
            Task.status != "completed",
        ).label("overdue_tasks"),
    ]


def hr_metrics(db, employee_id, start_date=None, end_date=None):
    """Counts recorded HR work, never substitutes task scores for HR activity."""
    def count(table, *conditions, timestamp=None, day=None, distinct=None):
        terms = list(conditions)
        if start_date is not None:
            if day is not None:
                terms.extend([day >= start_date, day <= end_date])
            elif timestamp is not None:
                start = datetime.combine(start_date, time.min, tzinfo=IST)
                end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=IST)
                terms.extend([timestamp >= start, timestamp < end])
        value = func.count(distinct.distinct()) if distinct is not None else func.count()
        return int(db.scalar(select(value).select_from(table).where(*terms)) or 0)

    leave_terms = [LeaveRequest.user_id == employee_id, LeaveRequest.status == "approved"]
    if start_date is not None:
        leave_terms += [LeaveRequest.start_date <= end_date, LeaveRequest.end_date >= start_date]
    return {
        "candidates_registered": count(candidates, candidates.c.created_by == employee_id,
                                       timestamp=candidates.c.created_at),
        "hiring_requests_supported": count(candidates, candidates.c.created_by == employee_id,
                                           timestamp=candidates.c.created_at,
                                           distinct=candidates.c.hiring_request_id),
        "interviews_coordinated": count(interviews, interviews.c.created_by == employee_id,
                                       timestamp=interviews.c.created_at),
        "interviews_completed": count(interviews, interviews.c.created_by == employee_id,
                                     interviews.c.status == "completed",
                                     timestamp=interviews.c.created_at),
        "rounds_reviewed": count(interviews, interviews.c.reviewed_by == employee_id,
                                 timestamp=interviews.c.reviewed_at),
        "onboardings_started": count(onboarding, onboarding.c.created_by == employee_id,
                                      timestamp=onboarding.c.created_at),
        "onboardings_completed": count(onboarding, onboarding.c.created_by == employee_id,
                                       onboarding.c.employee_user_id.is_not(None),
                                       onboarding.c.welcome_done.is_(True),
                                       onboarding.c.access_ready.is_(True),
                                       onboarding.c.orientation_done.is_(True),
                                       timestamp=onboarding.c.created_at),
        "daily_reports_submitted": count(reports, reports.c.reporter_id == employee_id,
                                         day=reports.c.report_date),
        "attendance_days": count(AttendanceRecord, AttendanceRecord.user_id == employee_id,
                                 day=AttendanceRecord.work_date),
        "completed_attendance_days": count(AttendanceRecord, AttendanceRecord.user_id == employee_id,
                                           AttendanceRecord.check_out_at.is_not(None),
                                           day=AttendanceRecord.work_date),
        "approved_leave_requests": count(LeaveRequest, *leave_terms),
    }


@router.get("/employee-performance")
def get_employee_performance(
    response: Response,
    role: Literal["developer", "project_manager", "hr"] | None = None,
    employee_id: str | None = None,
    include_inactive: bool = False,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"

    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only Admin can access employee performance analytics.",
        )

    now = datetime.now(IST)
    today = now.date()

    conditions = [
        User.role.in_(["developer", "project_manager", "hr"])
    ]

    if not include_inactive:
        conditions.append(User.is_active.is_(True))

    if role:
        conditions.append(User.role == role)

    if employee_id:
        conditions.append(User.id == employee_id)

    total_employees = db.scalar(
        select(func.count(User.id)).where(*conditions)
    ) or 0

    employees = db.execute(
        select(
            User.id,
            User.full_name,
            User.role,
            User.is_active,
        )
        .where(*conditions)
        .order_by(User.full_name, User.id)
        .offset(skip)
        .limit(limit)
    ).all()

    developer_ids = [
        employee.id
        for employee in employees
        if employee.role == "developer"
    ]

    manager_ids = [
        employee.id
        for employee in employees
        if employee.role == "project_manager"
    ]

    developer_metrics = {}
    manager_metrics = {}
    manager_projects = {}

    if developer_ids:
        rows = db.execute(
            select(
                Task.assigned_to.label("employee_id"),
                *task_metrics(today),
            )
            .where(Task.assigned_to.in_(developer_ids))
            .group_by(Task.assigned_to)
        ).mappings().all()

        developer_metrics = {
            row["employee_id"]: dict(row)
            for row in rows
        }

    if manager_ids:
        rows = db.execute(
            select(
                Project.manager_id.label("employee_id"),
                *task_metrics(today),
            )
            .select_from(Task)
            .join(Project, Project.id == Task.project_id)
            .where(Project.manager_id.in_(manager_ids))
            .group_by(Project.manager_id)
        ).mappings().all()

        manager_metrics = {
            row["employee_id"]: dict(row)
            for row in rows
        }

        project_rows = db.execute(
            select(
                Project.manager_id,
                func.count(Project.id),
            )
            .where(Project.manager_id.in_(manager_ids))
            .group_by(Project.manager_id)
        ).all()

        manager_projects = dict(project_rows)

    results = []

    for employee in employees:
        if employee.role == "hr":
            results.append({
                "employee_id": employee.id,
                "employee_name": employee.full_name,
                "role": employee.role,
                "is_active": employee.is_active,
                "metric_scope": "hr_operations",
                "hr_metrics": hr_metrics(db, employee.id),
                "completion_percentage": None,
                "verification_percentage": None,
            })
            continue
        if employee.role == "developer":
            metrics = developer_metrics.get(employee.id, {})
            scope = "assigned_tasks"
        else:
            metrics = manager_metrics.get(employee.id, {})
            scope = "managed_project_tasks"

        counts = {
            key: int(metrics.get(key, 0) or 0)
            for key in [
                "total_tasks",
                "pending_tasks",
                "in_progress_tasks",
                "in_review_tasks",
                "completed_tasks",
                "verified_tasks",
                "awaiting_verification_tasks",
                "changes_requested_tasks",
                "overdue_tasks",
            ]
        }

        results.append({
            "employee_id": employee.id,
            "employee_name": employee.full_name,
            "role": employee.role,
            "is_active": employee.is_active,
            "metric_scope": scope,
            "managed_projects": (
                manager_projects.get(employee.id, 0)
                if employee.role == "project_manager"
                else None
            ),
            **counts,
            "completion_percentage": percentage(
                counts["completed_tasks"],
                counts["total_tasks"],
            ),
            "verification_percentage": percentage(
                counts["verified_tasks"],
                counts["total_tasks"],
            ),
        })

    return {
        "as_of": now.isoformat(),
        "total_employees": total_employees,
        "skip": skip,
        "limit": limit,
        "employees": results,
    }



# Advanced employee performance and recorded activity trends.

def local_day(column):
    return cast(
        func.timezone("Asia/Kolkata", column),
        Date,
    )


@router.get("/employee-performance/{employee_id}/details")
def get_employee_performance_details(
    employee_id: str,
    response: Response,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"

    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only Admin can access employee performance analytics.",
        )

    employee = db.get(User, employee_id)

    if not employee or employee.role not in {
        "developer",
        "project_manager",
        "hr",
    }:
        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        )

    now = datetime.now(IST)
    today = now.date()

    end_date = end_date or today
    start_date = start_date or (end_date - timedelta(days=6))

    if start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date cannot be after end date.",
        )

    if end_date > today:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    if (end_date - start_date).days > 91:
        raise HTTPException(
            status_code=400,
            detail="Maximum report period is 92 days.",
        )

    if employee.role == "hr":
        metrics = hr_metrics(db, employee.id, start_date, end_date)
        return {
            "employee_id": employee.id,
            "employee_name": employee.full_name,
            "role": employee.role,
            "metric_scope": "hr_operations",
            "as_of": now.isoformat(),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "current_workload": {},
            "period_totals": metrics,
            "daily_trend": [],
            "metric_notes": [
                "Candidates, coordinated interviews and onboarding are attributed to their creation date.",
                "Completed interview and onboarding counts reflect the current status of records created in the period.",
                "Round reviews use their latest recorded review date; repeated reviews are not counted as separate events.",
                "Leave counts are approved requests overlapping the selected dates, not leave days.",
                "Attendance counts use recorded sessions, not inferred absence or attendance targets.",
            ],
        }

    start_at = datetime.combine(
        start_date,
        time.min,
        tzinfo=IST,
    )

    end_at = datetime.combine(
        end_date + timedelta(days=1),
        time.min,
        tzinfo=IST,
    )

    if employee.role == "developer":
        task_ids = select(Task.id).where(
            Task.assigned_to == employee.id
        )

        submission_scope = (
            TaskSubmission.submitted_by == employee.id
        )

        report_scope = (
            DailyWorkReport.developer_id == employee.id
        )

        time_scope = (
            TaskTimeSession.developer_id == employee.id
        )

        metric_scope = "personal_recorded_activity"

    else:
        project_ids = select(Project.id).where(
            Project.manager_id == employee.id
        )

        task_ids = select(Task.id).where(
            Task.project_id.in_(project_ids)
        )

        submission_scope = (
            TaskSubmission.task_id.in_(task_ids)
        )

        report_scope = (
            DailyWorkReport.project_id.in_(project_ids)
        )

        time_scope = (
            TaskTimeSession.task_id.in_(task_ids)
        )

        metric_scope = "managed_project_activity"

    # Current workload and estimates.

    estimate_row = db.execute(
        select(
            func.count(Task.id),
            func.count(Task.estimated_minutes),
            func.sum(Task.estimated_minutes),
        ).where(Task.id.in_(task_ids))
    ).one()

    total_tasks = int(estimate_row[0] or 0)
    estimated_tasks = int(estimate_row[1] or 0)

    estimated_minutes = (
        int(estimate_row[2])
        if estimate_row[2] is not None
        else None
    )

    stopped = TaskTimeSession.status == "stopped"

    time_row = db.execute(
        select(
            func.count(TaskTimeSession.id).filter(stopped),

            func.coalesce(
                func.sum(
                    TaskTimeSession.accumulated_ms
                ).filter(stopped),
                0,
            ),

            func.coalesce(
                func.sum(
                    TaskTimeSession.accumulated_ms
                ).filter(
                    stopped,
                    Task.estimated_minutes.is_not(None),
                ),
                0,
            ),

            func.count(TaskTimeSession.id).filter(
                TaskTimeSession.status.in_(
                    ["running", "paused"]
                )
            ),
        )
        .select_from(TaskTimeSession)
        .join(Task, Task.id == TaskTimeSession.task_id)
        .where(
            TaskTimeSession.task_id.in_(task_ids),
            time_scope,
        )
    ).one()

    # Historical work submission events.

    submission_day = local_day(TaskSubmission.created_at)

    submission_rows = db.execute(
        select(
            submission_day.label("day"),

            func.count(TaskSubmission.id).label(
                "work_submissions"
            ),

            func.count(TaskSubmission.id).filter(
                Task.due_date.is_not(None),
                submission_day <= Task.due_date,
            ).label("on_time_submissions"),

            func.count(TaskSubmission.id).filter(
                Task.due_date.is_not(None),
                submission_day > Task.due_date,
            ).label("late_submissions"),

            func.count(TaskSubmission.id).filter(
                Task.due_date.is_(None),
            ).label("submissions_without_due_date"),
        )
        .select_from(TaskSubmission)
        .join(Task, Task.id == TaskSubmission.task_id)
        .where(
            submission_scope,
            TaskSubmission.created_at >= start_at,
            TaskSubmission.created_at < end_at,
        )
        .group_by(submission_day)
    ).mappings().all()

    # Reports grouped by actual submission date.

    report_day = local_day(DailyWorkReport.submitted_at)

    report_rows = db.execute(
        select(
            report_day.label("day"),
            func.count(DailyWorkReport.id).label(
                "daily_reports_submitted"
            ),
        )
        .where(
            report_scope,
            DailyWorkReport.status == "submitted",
            DailyWorkReport.submitted_at >= start_at,
            DailyWorkReport.submitted_at < end_at,
        )
        .group_by(report_day)
    ).mappings().all()

    # Stopped sessions grouped by the day they ended.

    session_day = local_day(TaskTimeSession.stopped_at)

    session_rows = db.execute(
        select(
            session_day.label("day"),
            func.count(TaskTimeSession.id).label(
                "stopped_sessions"
            ),
            func.coalesce(
                func.sum(TaskTimeSession.accumulated_ms),
                0,
            ).label("stopped_session_ms"),
        )
        .where(
            time_scope,
            TaskTimeSession.status == "stopped",
            TaskTimeSession.stopped_at >= start_at,
            TaskTimeSession.stopped_at < end_at,
        )
        .group_by(session_day)
    ).mappings().all()

    # Create a continuous daily trend, including zero-activity days.

    trend_fields = [
        "work_submissions",
        "on_time_submissions",
        "late_submissions",
        "submissions_without_due_date",
        "daily_reports_submitted",
        "stopped_sessions",
        "stopped_session_ms",
    ]

    daily = {}

    for offset in range(
        (end_date - start_date).days + 1
    ):
        day = start_date + timedelta(days=offset)

        daily[day] = {
            "date": day.isoformat(),
            **{field: 0 for field in trend_fields},
        }

    for rows in [
        submission_rows,
        report_rows,
        session_rows,
    ]:
        for row in rows:
            day = row["day"]

            if day in daily:
                for key, value in row.items():
                    if key != "day":
                        daily[day][key] = int(value or 0)

    daily_trend = list(daily.values())

    totals = {
        field: sum(
            item[field] for item in daily_trend
        )
        for field in trend_fields
    }

    submissions_with_due_date = (
        totals["on_time_submissions"]
        + totals["late_submissions"]
    )

    totals["on_time_submission_percentage"] = percentage(
        totals["on_time_submissions"],
        submissions_with_due_date,
    )

    return {
        "employee_id": employee.id,
        "employee_name": employee.full_name,
        "role": employee.role,
        "metric_scope": metric_scope,
        "as_of": now.isoformat(),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),

        "current_workload": {
            "total_tasks": total_tasks,
            "estimated_tasks": estimated_tasks,
            "unestimated_tasks": (
                total_tasks - estimated_tasks
            ),
            "estimated_minutes": estimated_minutes,
            "stopped_sessions": int(time_row[0] or 0),
            "stopped_tracked_ms": int(time_row[1] or 0),
            "stopped_ms_on_estimated_tasks": int(
                time_row[2] or 0
            ),
            "open_sessions": int(time_row[3] or 0),
        },

        "period_totals": totals,
        "daily_trend": daily_trend,

        "metric_notes": [
            "Current workload is not restricted by the selected dates.",
            "Deadline metrics compare submission events against current task due dates.",
            "Resubmissions count as separate submission events.",
            "Stopped session duration is attributed to its ending date, not split across working days.",
            "Open sessions are excluded from finalized recorded time.",
            "PM metrics represent currently managed projects, not personal task execution.",
            "Missing activity does not establish poor employee performance.",
        ],
    }


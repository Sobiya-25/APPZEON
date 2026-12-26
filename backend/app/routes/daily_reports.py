from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    ActivityLog,
    DailyWorkReport,
    Notification,
    Project,
    ProjectMember,
    Task,
    TaskSubmission,
    User,
)
from app.routes.auth import get_current_user
from app.schemas.daily_report import (
    DailyReportDraftRequest,
    DailyReportDraftResponse,
    DailyReportFacts,
    DailyReportResponse,
    DailyReportSaveRequest,
    DailyReportSubmitRequest,
)
from app.services.ai_service import (
    AIServiceError,
    generate_ai_text,
)


router = APIRouter(
    prefix="/api/daily-reports",
    tags=["Daily Work Reports"],
)

IST = timezone(timedelta(hours=5, minutes=30))


def validate_report_date(report_date):
    if report_date > datetime.now(IST).date():
        raise HTTPException(
            status_code=422,
            detail="Reports cannot be created for future dates.",
        )

    if report_date == date.min:
        raise HTTPException(
            status_code=422,
            detail="Invalid report date.",
        )


def require_developer(user):
    if not user.is_active or user.role != "developer":
        raise HTTPException(
            status_code=403,
            detail="Only active developers can create reports.",
        )


def require_project_membership(db, user, project_id):
    require_developer(user)

    project = db.scalar(
        select(Project)
        .join(
            ProjectMember,
            ProjectMember.project_id == Project.id,
        )
        .where(
            Project.id == project_id,
            ProjectMember.developer_id == user.id,
        )
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Accessible project not found.",
        )

    return project


def shorten(value, maximum):
    text = " ".join((value or "").split())

    if len(text) > maximum:
        return text[:maximum - 3] + "..."

    return text


def local_time(value):
    return value.astimezone(IST).strftime("%H:%M")


def collect_report_facts(db, developer_id, project_id, report_date):
    start = datetime.combine(report_date, time.min, tzinfo=IST)
    end = start + timedelta(days=1)

    activity_filters = (
        ActivityLog.user_id == developer_id,
        ActivityLog.entity_type == "task",
        Task.project_id == project_id,
        ActivityLog.created_at >= start,
        ActivityLog.created_at < end,
    )

    activity_count, task_count = db.execute(
        select(
            func.count(ActivityLog.id),
            func.count(func.distinct(ActivityLog.entity_id)),
        )
        .select_from(ActivityLog)
        .join(Task, Task.id == ActivityLog.entity_id)
        .where(*activity_filters)
    ).one()

    activity_rows = db.execute(
        select(
            ActivityLog.action,
            ActivityLog.details,
            ActivityLog.created_at,
            Task.title,
        )
        .select_from(ActivityLog)
        .join(Task, Task.id == ActivityLog.entity_id)
        .where(*activity_filters)
        .order_by(
            ActivityLog.created_at.desc(),
            ActivityLog.id.desc(),
        )
        .limit(10)
    ).all()

    submission_filters = (
        TaskSubmission.submitted_by == developer_id,
        Task.project_id == project_id,
        TaskSubmission.created_at >= start,
        TaskSubmission.created_at < end,
    )

    submission_count = db.scalar(
        select(func.count(TaskSubmission.id))
        .select_from(TaskSubmission)
        .join(Task, Task.id == TaskSubmission.task_id)
        .where(*submission_filters)
    ) or 0

    submission_rows = db.execute(
        select(
            TaskSubmission.completion_description,
            TaskSubmission.created_at,
            Task.title,
        )
        .select_from(TaskSubmission)
        .join(Task, Task.id == TaskSubmission.task_id)
        .where(*submission_filters)
        .order_by(
            TaskSubmission.created_at.desc(),
            TaskSubmission.id.desc(),
        )
        .limit(10)
    ).all()

    return DailyReportFacts(
        activity_events=activity_count,
        tasks_with_activity=task_count,
        submissions=submission_count,
        activities=[
            (
                f"{local_time(created_at)} - "
                f"{shorten(title, 100)}: "
                f"{action.replace('_', ' ')}. "
                f"{shorten(details, 220)}"
            )
            for action, details, created_at, title in activity_rows
        ],
        submitted_work=[
            (
                f"{local_time(created_at)} - "
                f"{shorten(title, 100)}: "
                f"{shorten(description, 350)}"
            )
            for description, created_at, title in submission_rows
        ],
    )


def build_report_text(project_name, report_date, facts, summary=None):
    sections = [
        "Daily Work Report",
        f"Date: {report_date.isoformat()}",
        f"Project: {project_name}",
        "",
    ]

    if summary:
        sections.extend([
            "Suggested summary - review before submitting",
            summary,
            "",
        ])

    sections.extend([
        "Recorded Activity",
        f"- Task activity events: {facts.activity_events}",
        f"- Tasks with recorded activity: {facts.tasks_with_activity}",
        f"- Work submissions: {facts.submissions}",
        "",
        "Recent Activity (up to 10 entries)",
    ])

    sections.extend(
        [f"- {item}" for item in facts.activities]
        or ["- No recorded task activity."]
    )

    sections.extend([
        "",
        "Developer-Reported Work Submissions (up to 10)",
    ])

    sections.extend(
        [f"- {item}" for item in facts.submitted_work]
        or ["- No work submissions recorded."]
    )

    sections.extend([
        "",
        "Additional Work",
        "[Describe other work actually performed, if applicable.]",
        "",
        "Blockers",
        "[Enter actual blockers or confirm none.]",
        "",
        "Next Working Day",
        "[Enter your planned work.]",
    ])

    return "\n".join(sections)


def report_response(report, project_name, developer_name):
    return DailyReportResponse(
        id=report.id,
        project_id=report.project_id,
        project_name=project_name,
        developer_id=report.developer_id,
        developer_name=developer_name,
        report_date=report.report_date,
        report_text=report.report_text,
        activity_snapshot=report.activity_snapshot,
        status=report.status,
        version=report.version,
        submitted_at=report.submitted_at,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.post("/draft", response_model=DailyReportDraftResponse)
def generate_report_draft(
    data: DailyReportDraftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_report_date(data.report_date)

    project = require_project_membership(
        db, current_user, data.project_id
    )

    project_name = project.name

    facts = collect_report_facts(
        db,
        current_user.id,
        project.id,
        data.report_date,
    )

    # Release the read transaction before contacting Gemini.
    db.rollback()

    ai_used = False
    ai_message = None
    summary = None

    if data.use_ai:
        if facts.activity_events == 0 and facts.submissions == 0:
            ai_message = "No recorded activity to summarize."
        else:
            try:
                summary = generate_ai_text(
                    (
                        f"Recorded activity events: {facts.activity_events}. "
                        f"Distinct tasks with activity: {facts.tasks_with_activity}. "
                        f"Work submissions: {facts.submissions}."
                    ),
                    max_chars=600,
                    max_output_tokens=512,
                    system_instruction=(
                        "Write a short first-person professional work summary. "
                        "Use only the numeric facts provided. "
                        "Do not invent completed tasks, hours, testing results, "
                        "blockers, employee details or future plans. "
                        "Do not confuse work submission with approval. "
                        "Return one or two concise sentences."
                    ),
                )

                ai_used = True

            except AIServiceError:
                ai_message = (
                    "AI is temporarily unavailable. "
                    "A factual report draft is provided instead."
                )

    return DailyReportDraftResponse(
        project_id=data.project_id,
        report_date=data.report_date,
        facts=facts,
        draft=build_report_text(
            project_name, data.report_date, facts, summary
        ),
        ai_used=ai_used,
        ai_message=ai_message,
    )


@router.post("/save", response_model=DailyReportResponse)
def save_daily_report(
    data: DailyReportSaveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_report_date(data.report_date)

    project = require_project_membership(
        db, current_user, data.project_id
    )

    report = db.scalar(
        select(DailyWorkReport)
        .where(
            DailyWorkReport.project_id == project.id,
            DailyWorkReport.developer_id == current_user.id,
            DailyWorkReport.report_date == data.report_date,
        )
        .with_for_update()
    )

    if report is not None:
        if report.status != "draft":
            raise HTTPException(
                status_code=409,
                detail="Submitted reports cannot be edited.",
            )

        if data.version != report.version:
            raise HTTPException(
                status_code=409,
                detail="Report changed. Refresh before updating.",
            )

        report.version += 1

    else:
        if data.version != 0:
            raise HTTPException(
                status_code=409,
                detail="Refresh before saving a new report.",
            )

        report = DailyWorkReport(
            project_id=project.id,
            developer_id=current_user.id,
            report_date=data.report_date,
            status="draft",
            version=1,
        )

    facts = collect_report_facts(
        db,
        current_user.id,
        project.id,
        data.report_date,
    )

    report.report_text = data.report_text
    report.activity_snapshot = facts.model_dump(mode="json")
    report.updated_at = datetime.now(timezone.utc)

    db.add(report)

    project_name = project.name
    developer_name = current_user.full_name

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Report could not be saved. Refresh and retry.",
        ) from exc

    db.refresh(report)

    return report_response(report, project_name, developer_name)


@router.get("/", response_model=list[DailyReportResponse])
def list_daily_reports(
    project_id: str | None = Query(default=None),
    report_date: date | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not current_user.is_active:
        raise HTTPException(status_code=403, detail="Access denied.")

    statement = (
        select(
            DailyWorkReport,
            Project.name,
            User.full_name,
        )
        .join(Project, Project.id == DailyWorkReport.project_id)
        .join(User, User.id == DailyWorkReport.developer_id)
    )

    if current_user.role == "developer":
        statement = statement.where(
            DailyWorkReport.developer_id == current_user.id
        )

    elif current_user.role == "project_manager":
        statement = statement.where(
            Project.manager_id == current_user.id,
            DailyWorkReport.status == "submitted",
        )

    elif current_user.role == "admin":
        statement = statement.where(
            DailyWorkReport.status == "submitted"
        )

    else:
        raise HTTPException(status_code=403, detail="Access denied.")

    if project_id:
        statement = statement.where(
            DailyWorkReport.project_id == project_id
        )

    if report_date:
        statement = statement.where(
            DailyWorkReport.report_date == report_date
        )

    rows = db.execute(
        statement
        .order_by(
            DailyWorkReport.report_date.desc(),
            DailyWorkReport.created_at.desc(),
            DailyWorkReport.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    return [
        report_response(report, project_name, developer_name)
        for report, project_name, developer_name in rows
    ]


@router.post(
    "/{report_id}/submit",
    response_model=DailyReportResponse,
)
def submit_daily_report(
    report_id: str,
    data: DailyReportSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_developer(current_user)

    report = db.scalar(
        select(DailyWorkReport)
        .where(
            DailyWorkReport.id == report_id,
            DailyWorkReport.developer_id == current_user.id,
        )
        .with_for_update()
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    project = require_project_membership(
        db, current_user, report.project_id
    )

    if report.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Report has already been submitted.",
        )

    if report.version != data.version:
        raise HTTPException(
            status_code=409,
            detail="Report changed. Refresh before submitting.",
        )

    now = datetime.now(timezone.utc)

    report.status = "submitted"
    report.version += 1
    report.submitted_at = now
    report.updated_at = now

    manager = db.get(User, project.manager_id)

    if (
        manager is not None
        and manager.is_active
        and manager.role == "project_manager"
    ):
        db.add(
            Notification(
                recipient_id=manager.id,
                sender_id=current_user.id,
                project_id=project.id,
                notification_type="announcement",
                title="Daily work report submitted",
                message=(
                    f"{current_user.full_name} submitted a daily "
                    f"work report for {report.report_date.isoformat()} "
                    f"in {project.name}."
                ),
            )
        )

    project_name = project.name
    developer_name = current_user.full_name

    db.commit()
    db.refresh(report)

    return report_response(report, project_name, developer_name)

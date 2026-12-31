
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import sqlalchemy as s
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.database import get_db
from app.core.permissions import require_admin, require_roles
from app.models.entities import (
    User, Project, Client, ClientProjectLink,
    EmployeeProfile, BusinessMeeting, MeetingParticipant,
    LeaveRequest,
)
from app.models.business_operations import (
    hiring, candidates, interviews, onboarding,
    reports, invoices, payments, approvals,
)
from app.routes.meetings import lock_scheduler
from app.schemas.business_operations import (
    HiringCreate, HiringStatus, CandidateCreate, CandidateStage, CandidateEdit,
    InterviewCreate, InterviewDecision,
    OnboardingCreate, OnboardingUpdate, EmployeeLink,
    HRReportCreate, InvoiceCreate, PaymentCreate,
    PaymentReversal, Currency, HiringApprovalRequest, HiringApprovalDecision,
    InterviewerAuthorization, HiringRoundsUpdate,
)

IST = ZoneInfo("Asia/Kolkata")


def today():
    return datetime.now(IST).date()


def no_store(response: Response):
    response.headers["Cache-Control"] = "no-store"


hr = APIRouter(
    prefix="/api/hr",
    tags=["HR Management"],
    dependencies=[Depends(no_store)],
)

finance = APIRouter(
    prefix="/api/finance",
    tags=["Company Finance"],
    dependencies=[Depends(no_store), Depends(require_admin)],
)

recruiters = require_roles("admin", "hr")
requesters = require_roles("admin", "project_manager")
workspace_users = require_roles("admin", "project_manager", "developer", "hr")


def fail(message, code=409):
    raise HTTPException(status_code=code, detail=message)


def rows(db, query):
    return [dict(r) for r in db.execute(query).mappings()]


def row(db, table, record_id, lock=False):
    query = s.select(table).where(table.c.id == record_id)
    if lock:
        query = query.with_for_update()
    item = db.execute(query).mappings().first()
    if not item:
        fail("Record not found.", 404)
    return dict(item)


def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        fail("Duplicate record or conflicting database change.")


def insert(db, table, values):
    try:
        item = db.execute(
            table.insert().values(**values).returning(table)
        ).mappings().one()
        result = dict(item)
        commit(db)
        return result
    except IntegrityError:
        db.rollback()
        fail("Duplicate record or invalid relationship.")


def update(db, table, item, values):
    values["version"] = item["version"] + 1
    result = dict(db.execute(
        table.update()
        .where(table.c.id == item["id"])
        .values(**values).returning(table)
    ).mappings().one())
    commit(db)
    return result


def check_version(item, version):
    if item["version"] != version:
        fail("Record has changed. Refresh and try again.")


def pack_page(db, query, skip, limit):
    total = db.scalar(
        s.select(s.func.count()).select_from(query.order_by(None).subquery())
    ) or 0
    return {
        "items": rows(db, query.offset(skip).limit(limit)),
        "total": total,
    }


def add_candidate_progress(db, items):
    ids = [item["id"] for item in items]
    records_by_candidate = {i: [] for i in ids}
    for record in rows(db, s.select(
        interviews.c.id, interviews.c.candidate_id, interviews.c.round_number,
        interviews.c.status, interviews.c.review_status,
    ).where(interviews.c.candidate_id.in_(ids)).order_by(interviews.c.id)):
        records_by_candidate[record["candidate_id"]].append(record)
    for item in items:
        records = records_by_candidate[item["id"]]
        required = item["required_rounds"]
        cleared = {r["round_number"] for r in records
                   if r["status"] == "completed" and r["review_status"] == "cleared"}
        next_round = next((n for n in range(1, required + 1) if n not in cleared), None)
        pending = any(r["status"] == "scheduled" for r in records)
        legacy = any(r["round_number"] is None and r["status"] == "completed" for r in records)
        attempts = [r for r in records if r["round_number"] == next_round
                    and r["status"] != "cancelled"]
        eligible = item["stage"] in ("shortlisted", "interviewing")
        item.update(
            has_round_records=any(r["round_number"] is not None for r in records),
            has_pending_interview=pending,
            has_legacy_review=legacy,
            rounds_cleared=len(cleared.intersection(range(1, required + 1))),
            next_round=next_round,
            can_schedule=bool(eligible and not pending and not legacy and next_round is not None
                              and (not attempts or attempts[-1]["review_status"] == "retry")),
            ready_for_approval=bool(item["stage"] == "interviewing" and not pending
                                    and next_round is None),
        )


@hr.get("/workspace")
def hr_workspace(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(workspace_users),
):
    manager = user.role in ("admin", "hr")
    result = {}

    if user.role != "developer":
        query = s.select(hiring, s.select(candidates.c.id).where(
            candidates.c.hiring_request_id == hiring.c.id
        ).exists().label("has_candidates")).order_by(hiring.c.id.desc())
        if user.role == "project_manager":
            query = query.where(hiring.c.requested_by == user.id)
        result["hiring"] = pack_page(db, query, skip, limit)

    iq = s.select(
        interviews,
        candidates.c.full_name.label("candidate_name"),
        hiring.c.title.label("position"),
        User.full_name.label("interviewer_name"),
    ).join(
        candidates, candidates.c.id == interviews.c.candidate_id
    ).join(
        hiring, hiring.c.id == candidates.c.hiring_request_id
    ).join(User, User.id == interviews.c.interviewer_id)

    if user.role != "hr":
        iq = iq.where(interviews.c.interviewer_id == user.id)

    if user.role in ("project_manager", "developer"):
        iq = iq.where(
            interviews.c.status == "scheduled",
            interviews.c.interviewer_id == user.id,
        )

    result["interviews"] = pack_page(
        db, iq.order_by(interviews.c.starts_at.desc()), skip, limit
    )

    if user.role == "hr":
        cq = s.select(
            candidates,
            hiring.c.title.label("position"),
            s.select(onboarding.c.id).where(
                onboarding.c.candidate_id == candidates.c.id,
                onboarding.c.employee_user_id.is_not(None),
            ).exists().label("employee_linked"),
            s.select(approvals.c.id).where(
                approvals.c.candidate_id == candidates.c.id,
            ).exists().label("approval_started"),
            (hiring.c.required_rounds + candidates.c.extra_rounds).label("required_rounds")
        ).join(hiring, hiring.c.id == candidates.c.hiring_request_id)

        result["candidates"] = pack_page(
            db, cq.order_by(candidates.c.id.desc()), skip, limit
        )

        add_candidate_progress(db, result["candidates"]["items"])

    if manager:
        oq = s.select(
            onboarding,
            candidates.c.full_name.label("candidate_name"),
            candidates.c.email.label("candidate_email"),
        ).join(candidates, candidates.c.id == onboarding.c.candidate_id)

        result["onboarding"] = pack_page(
            db, oq.order_by(onboarding.c.joining_date), skip, limit
        )

        rq = s.select(
            reports, User.full_name.label("reporter_name")
        ).join(User, User.id == reports.c.reporter_id)

        if user.role == "hr":
            rq = rq.where(reports.c.reporter_id == user.id)

        result["reports"] = pack_page(
            db, rq.order_by(reports.c.report_date.desc()), skip, limit
        )

    if manager:
        result["staff"] = rows(db, s.select(
            User.id, User.full_name, User.role, User.can_conduct_interviews
        ).where(User.is_active.is_(True))
         .order_by(User.full_name))

    if user.role == "hr":
        result["interviewer_options"] = [person for person in result["staff"] if person["role"] in ("admin", "hr", "project_manager") or (person["role"] == "developer" and person["can_conduct_interviews"])]
        result["hiring_options"] = rows(db, s.select(
            hiring.c.id, hiring.c.title
        ).where(hiring.c.status.in_(["open", "in_progress"])))

        result["candidate_options"] = rows(db, s.select(
            candidates.c.id, candidates.c.full_name, candidates.c.stage,
            (hiring.c.required_rounds + candidates.c.extra_rounds).label("required_rounds")
        ).join(hiring, hiring.c.id == candidates.c.hiring_request_id).where(candidates.c.stage.in_(
            ["shortlisted", "interviewing", "selected"]
        )))
        add_candidate_progress(db, result["candidate_options"])

    if manager:
        aq = s.select(
            approvals, candidates.c.full_name.label("candidate_name"),
            candidates.c.email, candidates.c.qualification,
            candidates.c.experience_months, candidates.c.skills,
            candidates.c.stage.label("candidate_stage"),
            hiring.c.title.label("position"),
            (hiring.c.required_rounds + candidates.c.extra_rounds).label("required_rounds"),
            User.full_name.label("hr_name"),
        ).join(candidates, candidates.c.id == approvals.c.candidate_id
        ).join(hiring, hiring.c.id == candidates.c.hiring_request_id
        ).join(User, User.id == approvals.c.requested_by)
        result["approvals"] = pack_page(db, aq.order_by(
            s.case((approvals.c.status == "pending", 0), else_=1),
            approvals.c.id.desc()), skip, limit)
        # Forwarded candidate records only; do not return others' meeting URLs.
        ids = [item["candidate_id"] for item in result["approvals"]["items"]]
        history = rows(db, s.select(
            interviews.c.candidate_id, interviews.c.id, interviews.c.title,
            interviews.c.round_number, interviews.c.round_type, interviews.c.status,
            interviews.c.starts_at, interviews.c.ends_at, interviews.c.feedback,
            interviews.c.created_at,
            interviews.c.technical_score, interviews.c.communication_score,
            interviews.c.problem_solving_score, interviews.c.recommendation,
            interviews.c.review_status, interviews.c.review_notes, interviews.c.reviewed_at,
            User.full_name.label("interviewer_name"),
        ).join(User, User.id == interviews.c.interviewer_id).where(
            interviews.c.candidate_id.in_(ids)
        ).order_by(interviews.c.starts_at, interviews.c.id))
        for item in result["approvals"]["items"]:
            item["interview_history"] = [record for record in history
                                          if record["candidate_id"] == item["candidate_id"]
                                          and record["created_at"] <= item["created_at"]]
    if user.role == "admin":
        result["interviewers"] = pack_page(db, s.select(
            User.id, User.full_name, User.role, User.can_conduct_interviews
        ).where(User.role == "developer", User.is_active.is_(True)
        ).order_by(User.full_name, User.id), skip, limit)
        result["hr_summary"] = {
            "candidates": db.scalar(s.select(s.func.count()).select_from(candidates)) or 0,
            "interviews": db.scalar(s.select(s.func.count()).select_from(interviews)) or 0,
            "pending_approvals": db.scalar(s.select(s.func.count()).select_from(approvals).where(approvals.c.status == "pending")) or 0,
        }

    if user.role in ("admin", "project_manager"):
        pq = s.select(Project.id, Project.name)
        if user.role == "project_manager":
            pq = pq.where(Project.manager_id == user.id)
        result["projects"] = rows(db, pq.order_by(Project.name))

    return result


@hr.post("/hiring", status_code=201)
def create_hiring(
    data: HiringCreate,
    db: Session = Depends(get_db),
    user: User = Depends(requesters),
):
    values = data.model_dump()
    if data.project_id:
        project = db.get(Project, str(data.project_id))
        if not project or (
            user.role != "admin" and project.manager_id != user.id
        ):
            fail("Project not accessible.", 403)

    values["project_id"] = str(data.project_id) if data.project_id else None
    # HR_RECRUITMENT_NOTIFICATION
    from app.models.entities import Notification

    position = values.get("title") or "New position"

    hr_users = db.scalars(
        s.select(User).where(
            User.role == "hr",
            User.is_active.is_(True),
            User.id != user.id,
        )
    ).all()

    for recipient in hr_users:
        db.add(Notification(
            recipient_id=recipient.id,
            sender_id=user.id,
            notification_type="announcement",
            title="New Recruitment Request",
            message=f"{user.full_name} created a recruitment request for {position}.",
        ))

    return insert(db, hiring, {
        **values, "requested_by": user.id, "status": "open"
    })


@hr.patch("/hiring/{record_id}")
def change_hiring_status(
    record_id: int, data: HiringStatus,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    item = row(db, hiring, record_id, True)
    check_version(item, data.version)
    return update(db, hiring, item, {"status": data.status})


@hr.post("/candidates", status_code=201)
def create_candidate(
    data: CandidateCreate,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    if user.role != "hr":
        fail("Only HR can perform recruitment operations.", 403)

    request = row(db, hiring, data.hiring_request_id, True)

    if request["status"] not in ("open", "in_progress"):
        fail("This hiring request is not open.")

    values = data.model_dump()
    values["email"] = str(data.email).lower()

    return insert(db, candidates, {
        **values, "stage": "applied", "created_by": user.id
    })


@hr.patch("/candidates/{record_id}")
def edit_candidate(
    record_id: int, data: CandidateEdit,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("hr")),
):
    item = row(db, candidates, record_id, True)
    check_version(item, data.version)

    if item["stage"] not in ("applied", "shortlisted", "interviewing",
                             "awaiting_approval", "selected"):
        fail("Closed candidate records cannot be edited.")

    linked = db.scalar(s.select(onboarding.c.id).where(
        onboarding.c.candidate_id == record_id,
        onboarding.c.employee_user_id.is_not(None),
    ).limit(1))
    if linked is not None:
        fail("Candidate is already linked to an employee. Contact Admin.")

    values = data.model_dump(exclude_unset=True, exclude={"version"})
    values["email"] = str(data.email).lower()

    forwarded = db.scalar(s.select(approvals.c.id).where(
        approvals.c.candidate_id == record_id,
    ).limit(1))
    if forwarded is not None or item["stage"] in ("awaiting_approval", "selected"):
        if set(values) & {"qualification", "experience_months", "skills"}:
            fail("After forwarding, only name, email and phone corrections are allowed.")

    if any(key in values and values[key] is None
           for key in ("experience_months", "skills")):
        fail("Experience and skills cannot be empty.", 422)

    duplicate = db.scalar(s.select(candidates.c.id).where(
        candidates.c.hiring_request_id == item["hiring_request_id"],
        candidates.c.id != record_id,
        s.func.lower(candidates.c.email) == values["email"],
    ).limit(1))
    if duplicate is not None:
        fail("This email is already registered for the same hiring request.")

    try:
        return update(db, candidates, item, values)
    except IntegrityError:
        db.rollback()
        fail("Candidate details conflict with an existing record.")


@hr.patch("/candidates/{record_id}/stage")
def change_candidate_stage(
    record_id: int, data: CandidateStage,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    if user.role != "hr":
        fail("Only HR can perform recruitment operations.", 403)

    item = row(db, candidates, record_id, True)
    check_version(item, data.version)

    possible = {
        "applied": ["shortlisted", "rejected"],
        "shortlisted": ["rejected"],
        "interviewing": ["selected", "rejected"],
    }

    if data.stage not in possible.get(item["stage"], []):
        fail("Invalid candidate stage transition.")

    pending = db.scalar(s.select(s.func.count()).select_from(interviews).where(
        interviews.c.candidate_id == record_id,
        interviews.c.status == "scheduled",
    ))

    if pending:
        fail("Complete or cancel scheduled interviews first.")

    if data.stage == "selected":
        fail("Use completed round reviews and final Admin hiring approval.")

    return update(db, candidates, item, {"stage": data.stage})


@hr.post("/interviews", status_code=201)
def schedule_interview(
    data: InterviewCreate,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    if user.role != "hr":
        fail("Only HR can perform recruitment operations.", 403)

    lock_scheduler(db)
    candidate = row(db, candidates, data.candidate_id, True)

    if candidate["stage"] not in ("shortlisted", "interviewing"):
        fail("Shortlist the candidate before scheduling an interview.")

    hiring_request = row(db, hiring, candidate["hiring_request_id"])

    if data.round_number > hiring_request["required_rounds"] + candidate["extra_rounds"]:
        fail("Round exceeds the required interview rounds.", 422)

    pending = db.scalar(s.select(interviews.c.id).where(
        interviews.c.candidate_id == candidate["id"],
        interviews.c.status == "scheduled",
    ).limit(1))

    if pending:
        fail("Complete or cancel the existing scheduled interview first.")

    if db.scalar(s.select(interviews.c.id).where(
        interviews.c.candidate_id == candidate["id"],
        interviews.c.round_number.is_(None),
        interviews.c.status == "completed",
    ).limit(1)):
        fail("Review completed legacy interviews before scheduling another round.")

    cleared = db.scalar(s.select(
        s.func.count(s.distinct(interviews.c.round_number))
    ).where(
        interviews.c.candidate_id == candidate["id"],
        interviews.c.status == "completed",
        interviews.c.review_status == "cleared",
        interviews.c.round_number < data.round_number,
    )) or 0

    if cleared != data.round_number - 1:
        fail("HR must clear all earlier rounds before scheduling this round.")

    previous_attempt = db.execute(s.select(interviews).where(
        interviews.c.candidate_id == candidate["id"],
        interviews.c.round_number == data.round_number,
        interviews.c.status != "cancelled",
    ).order_by(interviews.c.id.desc()).limit(1)).mappings().first()

    if previous_attempt and previous_attempt["review_status"] != "retry":
        fail("This round already exists. Review its feedback before another attempt.")


    if data.starts_at <= datetime.now(timezone.utc):
        fail("Select a future interview time.", 422)

    interviewer = db.scalar(s.select(User).where(
        User.id == str(data.interviewer_id),
        User.is_active.is_(True),
    ).with_for_update())

    if not interviewer:
        fail("Select an active interviewer.", 422)
    if interviewer.role not in ("admin", "hr", "project_manager", "developer") or (
        interviewer.role == "developer" and not interviewer.can_conduct_interviews
    ):
        fail("Developer must be authorized by Admin before receiving interviews.", 403)

    overlap = db.scalar(s.select(interviews.c.id).where(
        interviews.c.status == "scheduled",
        s.or_(
            interviews.c.interviewer_id == interviewer.id,
            interviews.c.candidate_id == data.candidate_id,
        ),
        interviews.c.starts_at < data.ends_at,
        interviews.c.ends_at > data.starts_at,
    ).limit(1))

    meeting = db.scalar(s.select(BusinessMeeting.id).join(
        MeetingParticipant,
        MeetingParticipant.meeting_id == BusinessMeeting.id,
    ).where(
        MeetingParticipant.user_id == interviewer.id,
        MeetingParticipant.rsvp_status != "declined",
        BusinessMeeting.status == "scheduled",
        BusinessMeeting.starts_at < data.ends_at,
        BusinessMeeting.ends_at > data.starts_at,
    ).limit(1))

    leave = db.scalar(s.select(LeaveRequest.id).where(
        LeaveRequest.user_id == interviewer.id,
        LeaveRequest.status == "approved",
        LeaveRequest.start_date <= data.ends_at.astimezone(IST).date(),
        LeaveRequest.end_date >= data.starts_at.astimezone(IST).date(),
    ).limit(1))

    if overlap or meeting or leave:
        fail("Interview scheduling conflict or approved leave.")

    db.execute(candidates.update().where(
        candidates.c.id == candidate["id"]
    ).values(
        stage="interviewing",
        version=candidate["version"] + 1,
    ))

    values = data.model_dump()
    values["interviewer_id"] = interviewer.id

    notify_interview_assignment(
        db,
        interviewer.id,
        user.id,
        data.title,
        data.starts_at,
        data.ends_at,
    )

    return insert(db, interviews, {
        **values, "created_by": user.id,
        "status": "scheduled",
    })


@hr.patch("/interviews/{record_id}")
def finish_interview(
    record_id: int, data: InterviewDecision,
    db: Session = Depends(get_db),
    user: User = Depends(workspace_users),
):
    item = row(db, interviews, record_id, True)

    if user.role != "hr" and item["interviewer_id"] != user.id:
        fail("Interview not accessible.", 403)

    if data.status == "cancelled" and user.role not in ("admin", "hr"):
        fail("Only HR or Admin can cancel an interview.", 403)

    check_version(item, data.version)

    if item["status"] != "scheduled":
        fail("Only scheduled interviews can be updated.")

    if data.status == "completed":
        if item["interviewer_id"] != user.id:
            fail("Only the assigned interviewer can submit feedback.", 403)

        if item["starts_at"] > datetime.now(timezone.utc):
            fail("Interview has not started yet.")
        if not data.feedback or not data.feedback.strip():
            fail("Interview feedback is required.", 422)

        if item["round_number"] is not None:
            if (
                data.technical_score is None
                or data.communication_score is None
                or data.problem_solving_score is None
                or data.recommendation is None
            ):
                fail("Complete all ratings and select a recommendation.", 422)

    from app.models.entities import Notification

    if data.status == "cancelled":
        db.add(Notification(
            recipient_id=item["interviewer_id"],
            sender_id=user.id,
            notification_type="announcement",
            title="Interview Cancelled",
            message=f"The interview {item['title']} has been cancelled by {user.full_name}.",
        ))

    elif data.status == "completed":
        recipients = db.scalars(
            s.select(User).where(
                User.is_active.is_(True),
                User.id != user.id,
                User.role == "hr",
            )
        ).all()

        for recipient in recipients:
            db.add(Notification(
                recipient_id=recipient.id,
                sender_id=user.id,
                notification_type="announcement",
                title="Interview Feedback Submitted",
                message=f"{user.full_name} completed the interview {item['title']}. Open HR Management to review the feedback.",
            ))

    values = {
        "status": data.status,
        "feedback": data.feedback,
    }

    if data.status == "completed":
        values.update({
            "technical_score": data.technical_score,
            "communication_score": data.communication_score,
            "problem_solving_score": data.problem_solving_score,
            "recommendation": data.recommendation,
            "review_status": (
                "pending" if item["round_number"] is not None else None
            ),
        })

    return update(db, interviews, item, values)


@hr.post("/onboarding", status_code=201)
def create_onboarding(
    data: OnboardingCreate,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    if user.role != "hr":
        fail("Only HR can start onboarding.", 403)
    candidate = row(db, candidates, data.candidate_id, True)

    if candidate["stage"] != "selected":
        fail("Only selected candidates can be onboarded.")

    return insert(db, onboarding, {
        **data.model_dump(),
        "created_by": user.id,
    })


@hr.patch("/onboarding/{record_id}")
def update_onboarding(
    record_id: int, data: OnboardingUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    item = row(db, onboarding, record_id, True)
    check_version(item, data.version)

    return update(
        db, onboarding, item,
        data.model_dump(exclude={"version"})
    )


@hr.patch("/onboarding/{record_id}/employee")
def link_employee(
    record_id: int, data: EmployeeLink,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    snapshot = row(db, onboarding, record_id)
    candidate = row(db, candidates, snapshot["candidate_id"], True)
    item = row(db, onboarding, record_id, True)
    check_version(item, data.version)

    employee = db.get(User, str(data.employee_user_id))

    if (
        not employee or not employee.is_active
        or employee.email.lower() != candidate["email"].lower()
    ):
        fail("Select an active employee account matching the candidate email.")

    if item["employee_user_id"] and item["employee_user_id"] != employee.id:
        fail("An employee account is already linked.")

    profile = db.scalar(s.select(EmployeeProfile).where(
        EmployeeProfile.user_id == employee.id
    ).with_for_update())

    if not profile:
        fail("Initialize the employee profile first.")

    if profile.joining_date and profile.joining_date != item["joining_date"]:
        fail("Existing employee joining date differs. Review the employee profile.")

    profile.joining_date = item["joining_date"]
    profile.version += 1

    return update(db, onboarding, item, {
        "employee_user_id": employee.id
    })


@hr.post("/reports", status_code=201)
def create_hr_report(
    data: HRReportCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("hr")),
):
    if data.report_date > today():
        fail("Future daily reports are not allowed.", 422)

    notify_hiring_roles(db, user, ("admin",), "HR daily report submitted",
                        f"{user.full_name} submitted an HR daily report for {data.report_date}.")
    return insert(db, reports, {
        **data.model_dump(), "reporter_id": user.id
    })


def collect_hr_schedule(db, start_date, end_date):
    start = datetime.combine(start_date, datetime.min.time(), tzinfo=IST)
    end = datetime.combine(
        end_date + timedelta(days=1),
        datetime.min.time(), tzinfo=IST
    )

    result = []

    for item in rows(db, s.select(
        interviews, candidates.c.full_name.label("candidate_name")
    ).join(candidates, candidates.c.id == interviews.c.candidate_id).where(
        interviews.c.starts_at < end,
        interviews.c.ends_at > start,
    )):
        begins = item["starts_at"].astimezone(IST)

        result.append({
            "source": "hr_interview",
            "source_id": str(item["id"]),
            "title": item["title"],
            "category": "interview",
            "activity_date": max(begins.date(), start_date),
            "scheduled_time": begins.time() if begins.date() >= start_date else datetime.min.time(),
            "starts_at": begins,
            "ends_at": item["ends_at"].astimezone(IST),
            "description": "Candidate: " + item["candidate_name"],
            "status": item["status"],
        })

    for item in rows(db, s.select(
        onboarding, candidates.c.full_name.label("candidate_name")
    ).join(candidates, candidates.c.id == onboarding.c.candidate_id).where(
        onboarding.c.joining_date >= start_date,
        onboarding.c.joining_date <= end_date,
    )):
        completed = (
            item["employee_user_id"]
            and item["welcome_done"]
            and item["access_ready"]
            and item["orientation_done"]
        )

        result.append({
            "source": "hr_onboarding",
            "source_id": str(item["id"]),
            "title": "Onboarding: " + item["candidate_name"],
            "category": "onboarding",
            "activity_date": item["joining_date"],
            "status": "completed" if completed else "scheduled",
        })

    return result


# CLIENT INVOICES AND PAYMENTS


def money(value):
    return format(Decimal(value or 0), ".2f")


def payment_total(db, invoice_id):
    return db.scalar(s.select(s.func.coalesce(
        s.func.sum(payments.c.amount), 0
    )).where(
        payments.c.invoice_id == invoice_id,
        payments.c.reversed_at.is_(None),
    )) or Decimal("0")


def invoice_view(db, item):
    paid = payment_total(db, item["id"])
    balance = item["amount"] - paid

    if item["state"] == "void":
        status = "void"
        balance = Decimal("0")
    elif balance == 0:
        status = "paid"
    elif item["due_date"] < today():
        status = "overdue"
    elif paid > 0:
        status = "partial"
    else:
        status = "pending"

    return {
        **item,
        "invoice_number": f"TSK-INV-{item['id']:05d}",
        "amount": money(item["amount"]),
        "paid_amount": money(paid),
        "balance": money(balance),
        "status": status,
    }


@finance.get("/options")
def finance_options(db: Session = Depends(get_db)):
    return {
        "clients": rows(db, s.select(
            Client.id, Client.name, Client.company
        ).order_by(Client.company, Client.name)),
        "projects": rows(db, s.select(
            Project.id, Project.name, ClientProjectLink.client_id
        ).join(ClientProjectLink, ClientProjectLink.project_id == Project.id)),
    }


@finance.post("/invoices", status_code=201)
def issue_invoice(
    data: InvoiceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    client = db.get(Client, data.client_id)

    if not client:
        fail("Client not found.", 404)

    if data.invoice_date > today() or data.due_date < data.invoice_date:
        fail("Invalid invoice date or due date.", 422)

    if data.project_id:
        link = db.get(ClientProjectLink, str(data.project_id))
        if not link or link.client_id != data.client_id:
            fail("Project does not belong to the selected client.", 422)

    existing = db.execute(s.select(invoices).where(
        invoices.c.request_id == str(data.request_id)
    )).mappings().first()

    if existing:
        old = dict(existing)
        expected = data.model_dump()
        expected["request_id"] = str(data.request_id)
        expected["project_id"] = str(data.project_id) if data.project_id else None

        if any(old[key] != value for key, value in expected.items()):
            fail("Request ID already used with different invoice details.")
        return invoice_view(db, old)

    values = data.model_dump()
    values["project_id"] = str(data.project_id) if data.project_id else None
    values["request_id"] = str(data.request_id)

    item = insert(db, invoices, {
        **values,
        "client_name": client.company or client.name,
        "client_email": client.email,
        "created_by": user.id,
        "state": "issued",
    })

    return invoice_view(db, item)


@finance.get("/invoices")
def list_invoices(
    currency: Currency = "INR",
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    page = pack_page(db, s.select(invoices).where(
        invoices.c.currency == currency
    ).order_by(invoices.c.id.desc()), skip, limit)

    page["items"] = [invoice_view(db, item) for item in page["items"]]
    return page


@finance.get("/invoices/{invoice_id}")
def invoice_details(invoice_id: int, db: Session = Depends(get_db)):
    item = invoice_view(db, row(db, invoices, invoice_id))

    item["payments"] = [
        {**payment, "amount": money(payment["amount"])}
        for payment in rows(db, s.select(payments).where(
            payments.c.invoice_id == invoice_id
        ).order_by(payments.c.id.desc()))
    ]

    return item


@finance.post("/invoices/{invoice_id}/payments", status_code=201)
def record_payment(
    invoice_id: int, data: PaymentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    invoice = row(db, invoices, invoice_id, True)

    existing = db.execute(s.select(payments).where(
        payments.c.request_id == str(data.request_id)
    )).mappings().first()

    if existing:
        old = dict(existing)
        expected = data.model_dump(exclude={"request_id"})
        if old["invoice_id"] != invoice_id or any(
            old[key] != value for key, value in expected.items()
        ):
            fail("Payment request ID already used.")
        return invoice_view(db, invoice)

    if invoice["state"] != "issued":
        fail("Payment cannot be recorded for a void invoice.")

    if not invoice["invoice_date"] <= data.payment_date <= today():
        fail("Invalid payment date.", 422)

    balance = invoice["amount"] - payment_total(db, invoice_id)

    if data.amount > balance:
        fail("Payment exceeds the outstanding invoice balance.")

    values = data.model_dump()
    values["request_id"] = str(data.request_id)

    insert(db, payments, {
        **values, "invoice_id": invoice_id, "created_by": user.id
    })

    return invoice_view(db, invoice)


@finance.patch("/payments/{payment_id}/reverse")
def reverse_payment(
    payment_id: int, data: PaymentReversal,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    payment = row(db, payments, payment_id)
    invoice = row(db, invoices, payment["invoice_id"], True)
    payment = row(db, payments, payment_id, True)

    if payment["reversed_at"]:
        fail("Payment has already been reversed.")

    update(db, payments, payment, {
        "reversed_at": datetime.now(timezone.utc),
        "reversed_by": user.id,
        "reversal_reason": data.reason,
    })

    return invoice_view(db, invoice)


@finance.patch("/invoices/{invoice_id}/void")
def void_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    item = row(db, invoices, invoice_id, True)

    if item["state"] == "void":
        fail("Invoice is already void.")

    if payment_total(db, invoice_id) > 0:
        fail("An invoice with recorded payments cannot be voided.")

    return invoice_view(db, update(db, invoices, item, {"state": "void"}))


@finance.get("/revenue")
def revenue_analytics(
    currency: Currency = "INR",
    db: Session = Depends(get_db),
):
    month = today().replace(day=1)
    previous = (month - timedelta(days=1)).replace(day=1)

    def received(start, end):
        return db.scalar(s.select(s.func.coalesce(
            s.func.sum(payments.c.amount), 0
        )).join(
            invoices, invoices.c.id == payments.c.invoice_id
        ).where(
            invoices.c.currency == currency,
            invoices.c.state == "issued",
            payments.c.reversed_at.is_(None),
            payments.c.payment_date >= start,
            payments.c.payment_date < end,
        )) or Decimal("0")

    current_amount = received(month, today() + timedelta(days=1))
    previous_amount = received(previous, month)

    growth = None
    if previous_amount > 0:
        growth = money(
            (current_amount - previous_amount) * 100 / previous_amount
        )

    monthly = []
    cursor = month
    next_month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)

    for _ in range(6):
        monthly.append({
            "month": cursor.strftime("%b %Y"),
            "received": money(received(cursor, next_month)),
        })
        next_month = cursor
        cursor = (cursor - timedelta(days=1)).replace(day=1)

    invoice_sum = s.select(
        payments.c.invoice_id,
        s.func.sum(payments.c.amount).label("paid"),
    ).where(
        payments.c.reversed_at.is_(None)
    ).group_by(payments.c.invoice_id).subquery()

    remaining = invoices.c.amount - s.func.coalesce(invoice_sum.c.paid, 0)

    base = s.select(
        s.func.coalesce(s.func.sum(remaining), 0)
    ).select_from(invoices).outerjoin(
        invoice_sum, invoice_sum.c.invoice_id == invoices.c.id
    ).where(
        invoices.c.currency == currency,
        invoices.c.state == "issued",
    )

    return {
        "currency": currency,
        "as_of": today(),
        "current_month": month.strftime("%B %Y"),
        "previous_month": previous.strftime("%B %Y"),
        "current_month_received": money(current_amount),
        "previous_month_received": money(previous_amount),
        "growth_percentage": growth,
        "outstanding": money(db.scalar(base)),
        "overdue": money(db.scalar(base.where(invoices.c.due_date < today()))),
        "monthly": list(reversed(monthly)),
        "metric_scope": "Recorded collections, excluding reversed payments.",
    }


# HR_INTERVIEW_NOTIFICATION_EVENTS

def interview_assignment_message(title, starts_at, ends_at):
    start = starts_at.astimezone(IST).strftime(
        "%d %b %Y, %I:%M %p"
    )
    end = ends_at.astimezone(IST).strftime(
        "%d %b %Y, %I:%M %p"
    )

    return (
        f"You have been assigned an interview: {title}. "
        f"Scheduled from {start} to {end} IST. "
        "Open Recruitment and select Interviews for details."
    )

def notify_interview_assignment(
    db, interviewer_id, sender_id, title, starts_at, ends_at
):
    from app.models.entities import Notification

    db.add(Notification(
        recipient_id=interviewer_id,
        sender_id=sender_id,
        notification_type="announcement",
        title="New Interview Assignment",
        message=interview_assignment_message(
            title, starts_at, ends_at
        ),
    ))


@hr.get("/my-interview-access")
def my_interview_access(
    db: Session = Depends(get_db),
    user: User = Depends(workspace_users),
):
    count = db.scalar(
        s.select(s.func.count())
        .select_from(interviews)
        .where(
            interviews.c.interviewer_id == user.id,
            interviews.c.status == "scheduled",
        )
    ) or 0

    return {
        "pending_count": count,
        "can_access": count > 0,
    }


from app.schemas.business_operations import InterviewRoundReview

@hr.patch("/interviews/{record_id}/round-review")
def review_interview_round(
    record_id: int,
    data: InterviewRoundReview,
    db: Session = Depends(get_db),
    user: User = Depends(recruiters),
):
    if user.role != "hr":
        fail("Only HR can review interview rounds.", 403)

    snapshot = row(db, interviews, record_id)
    candidate = row(db, candidates, snapshot["candidate_id"], True)
    item = row(db, interviews, record_id, True)

    check_version(item, data.version)

    if candidate["stage"] != "interviewing":
        fail("Candidate is no longer in the interview process.")

    if item["round_number"] is None:
        if item["status"] != "completed":
            fail("Only completed legacy interviews can be reviewed.")

        if item["review_status"] in ("cleared", "retry"):
            fail("This round review has already been finalized.")

        if not item.get("feedback") or not item["feedback"].strip():
            fail("Existing interviewer feedback is required.")

        if not data.review_notes.strip():
            fail("HR review notes are required.", 422)

        round_number = data.legacy_round_number
        round_type = data.legacy_round_type

        if round_number is None or round_type is None:
            fail("Select the legacy interview round and type.", 422)

        request = row(db, hiring, candidate["hiring_request_id"])

        if round_number > request["required_rounds"] + candidate["extra_rounds"]:
            fail("Round exceeds the required recruitment rounds.", 422)

        pending = db.scalar(s.select(interviews.c.id).where(
            interviews.c.candidate_id == candidate["id"],
            interviews.c.status == "scheduled",
        ).limit(1))

        if pending:
            fail("Complete or cancel the existing scheduled interview first.")

        conflicting = db.scalar(s.select(interviews.c.id).where(
            interviews.c.candidate_id == candidate["id"],
            interviews.c.round_number >= round_number,
            interviews.c.status != "cancelled",
        ).limit(1))

        if conflicting:
            fail("A structured interview already exists for this or a later round.")

        earlier = db.scalar(
            s.select(s.func.count(s.distinct(interviews.c.round_number)))
            .where(
                interviews.c.candidate_id == candidate["id"],
                interviews.c.round_number < round_number,
                interviews.c.status == "completed",
                interviews.c.review_status == "cleared",
            )
        ) or 0

        if earlier != round_number - 1:
            fail("HR must clear all earlier rounds first.")

        values = {
            "review_status": data.review_status,
            "review_notes": data.review_notes,
            "reviewed_by": user.id,
            "reviewed_at": datetime.now(timezone.utc),
        }

        # A held legacy interview remains available for further review.
        # Only finalized clearance or retry assigns the structured round.
        if data.review_status in ("cleared", "retry"):
            values["round_number"] = round_number
            values["round_type"] = round_type

        return update(db, interviews, item, values)

    if data.legacy_round_number is not None or data.legacy_round_type is not None:
        fail("Legacy round fields cannot modify a structured interview.", 422)

    if item["status"] != "completed" or item["round_number"] is None:
        fail("Only completed structured rounds can be reviewed.")

    if item["review_status"] in ("cleared", "retry"):
        fail("This round review has already been finalized.")

    newer = db.scalar(s.select(interviews.c.id).where(
        interviews.c.candidate_id == item["candidate_id"],
        interviews.c.round_number == item["round_number"],
        interviews.c.id > item["id"],
        interviews.c.status != "cancelled",
    ).limit(1))

    if newer:
        fail("Review the latest interview attempt.")

    if data.review_status == "cleared" and item["recommendation"] != "pass":
        fail("A positive interviewer recommendation is required to clear this round.")

    if not data.review_notes.strip():
        fail("HR review notes are required.", 422)

    return update(db, interviews, item, {
        "review_status": data.review_status,
        "review_notes": data.review_notes,
        "reviewed_by": user.id,
        "reviewed_at": datetime.now(timezone.utc),
    })

@hr.get("/employee-directory")
def hr_employee_directory(
    search: str = Query("", max_length=100),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("hr")),
):
    query = s.select(
        User.id, User.full_name, User.role, User.email,
        EmployeeProfile.department, EmployeeProfile.designation,
        EmployeeProfile.joining_date, EmployeeProfile.skills,
    ).select_from(User).outerjoin(
        EmployeeProfile, EmployeeProfile.user_id == User.id
    ).where(User.is_active.is_(True))
    if search.strip():
        query = query.where(s.or_(
            User.full_name.icontains(search.strip(), autoescape=True),
            EmployeeProfile.department.icontains(search.strip(), autoescape=True),
            EmployeeProfile.designation.icontains(search.strip(), autoescape=True),
        ))
    return pack_page(db, query.order_by(User.full_name, User.id), skip, limit)

def notify_hiring_roles(db, sender, roles, title, message):
    from app.models.entities import Notification
    recipients = db.scalars(s.select(User).where(
        User.role.in_(roles), User.is_active.is_(True), User.id != sender.id,
    )).all()
    for recipient in recipients:
        db.add(Notification(recipient_id=recipient.id, sender_id=sender.id,
                            notification_type="announcement", title=title, message=message))


def require_all_rounds_cleared(db, candidate):
    request = row(db, hiring, candidate["hiring_request_id"])
    required = request["required_rounds"] + candidate["extra_rounds"]
    if db.scalar(s.select(interviews.c.id).where(
        interviews.c.candidate_id == candidate["id"], interviews.c.status == "scheduled"
    ).limit(1)):
        fail("Complete or cancel all scheduled interviews first.")
    cleared = set(db.scalars(s.select(interviews.c.round_number).where(
        interviews.c.candidate_id == candidate["id"],
        interviews.c.status == "completed", interviews.c.review_status == "cleared",
    )).all())
    if not set(range(1, required + 1)).issubset(cleared):
        fail("HR must clear every required interview round before final approval.")
    return required


@hr.post("/candidates/{record_id}/approval", status_code=201)
def submit_hiring_approval(record_id: int, data: HiringApprovalRequest,
                           db: Session = Depends(get_db), user: User = Depends(require_roles("hr"))):
    candidate = row(db, candidates, record_id, True)
    check_version(candidate, data.version)
    if candidate["stage"] != "interviewing":
        fail("Only candidates in the interview process can be forwarded.")
    require_all_rounds_cleared(db, candidate)
    db.execute(candidates.update().where(candidates.c.id == record_id).values(
        stage="awaiting_approval", version=candidate["version"] + 1))
    notify_hiring_roles(db, user, ("admin",), "Hiring approval requested",
                        f"HR forwarded a candidate for final hiring approval. Open HR Management / Hiring Approvals.")
    return insert(db, approvals, {
        "candidate_id": record_id, "requested_by": user.id,
        "hr_recommendation": data.hr_recommendation, "hr_notes": data.hr_notes, "status": "pending",
    })


@hr.patch("/approvals/{record_id}")
def decide_hiring_approval(record_id: int, data: HiringApprovalDecision,
                           db: Session = Depends(get_db), user: User = Depends(require_admin)):
    snapshot = row(db, approvals, record_id)
    candidate = row(db, candidates, snapshot["candidate_id"], True)
    item = row(db, approvals, record_id, True)
    check_version(item, data.version)
    if item["status"] != "pending" or candidate["stage"] != "awaiting_approval":
        fail("This approval is no longer pending.")
    required = require_all_rounds_cleared(db, candidate)
    values = {"version": candidate["version"] + 1}
    if data.decision == "approved":
        values["stage"] = "selected"
    elif data.decision == "rejected":
        values["stage"] = "rejected"
    else:
        if required >= 8:
            fail("Maximum of eight rounds reached. Approve or reject this application.")
        values.update(stage="interviewing", extra_rounds=candidate["extra_rounds"] + 1)
    db.execute(candidates.update().where(candidates.c.id == candidate["id"]).values(**values))
    notify_hiring_roles(db, user, ("hr",), "Hiring approval decision",
                        f"Admin recorded a hiring decision ({data.decision}). Open Hiring Approvals for details.")
    return update(db, approvals, item, {
        "status": data.decision, "admin_notes": data.admin_notes,
        "decided_by": user.id, "decided_at": datetime.now(timezone.utc),
    })


@hr.patch("/interviewers/{employee_id}")
def authorize_interviewer(employee_id: str, data: InterviewerAuthorization,
                          db: Session = Depends(get_db), user: User = Depends(require_admin)):
    employee = db.scalar(s.select(User).where(User.id == employee_id).with_for_update())
    if not employee or employee.role != "developer" or not employee.is_active:
        fail("Select an active developer.", 404)
    employee.can_conduct_interviews = data.enabled
    commit(db)
    return {"id": employee.id, "can_conduct_interviews": employee.can_conduct_interviews}


@hr.patch("/hiring/{record_id}/rounds")
def configure_hiring_rounds(record_id: int, data: HiringRoundsUpdate,
                            db: Session = Depends(get_db), user: User = Depends(require_roles("hr"))):
    request = row(db, hiring, record_id, True)
    check_version(request, data.version)
    if request["status"] not in ("open", "in_progress"):
        fail("Only open recruitment requests can be configured.")
    if db.scalar(s.select(candidates.c.id).where(candidates.c.hiring_request_id == record_id).limit(1)):
        fail("Configure rounds before registering candidates.")
    return update(db, hiring, request, {"required_rounds": data.required_rounds})

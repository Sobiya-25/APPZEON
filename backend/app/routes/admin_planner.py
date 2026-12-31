from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db

from app.models.entities import (
    AdminPlanItem,
    BusinessMeeting,
    Client,
    EmployeeProfile,
    PersonalTodo,
    Project,
    Task,
    User,
)

from app.core.permissions import require_admin

from app.schemas.admin_plan import (
    AdminPlanCreate,
    AdminPlanUpdate,
    AdminPlanStatusUpdate,
    AdminPlanResponse,
    PlannerCalendarResponse,
)


router = APIRouter(
    prefix="/api/admin/planner",
    tags=["Admin Daily Planner"],
)

IST = timezone(
    timedelta(hours=5, minutes=30)
)


def current_time():
    return datetime.now(IST)


def day_start(value: date):
    return datetime.combine(
        value,
        time.min,
        tzinfo=IST,
    )


def get_plan(
    db: Session,
    plan_id: UUID,
    lock: bool = False,
):
    statement = select(AdminPlanItem).where(
        AdminPlanItem.id == str(plan_id)
    )

    if lock:
        statement = statement.with_for_update()

    plan = db.scalar(statement)

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Plan item not found.",
        )

    return plan


def check_version(plan, version):
    if plan.version != version:
        raise HTTPException(
            status_code=409,
            detail=(
                "This plan was updated by another request. "
                "Refresh and try again."
            ),
        )


def save_plan(db, plan):
    try:
        db.commit()
        db.refresh(plan)

    except Exception:
        db.rollback()
        raise

    return plan


def manual_activity(plan):
    return {
        "source": "manual",
        "source_id": plan.id,

        "title": plan.title,
        "category": plan.category,

        "activity_date": plan.plan_date,
        "scheduled_time": plan.scheduled_time,

        "description": plan.description,

        "status": plan.status,
        "priority": plan.priority,
        "version": plan.version,
    }


def activity_sort_key(activity):
    return (
        activity["activity_date"],
        activity.get("scheduled_time") or time.max,
        activity["title"].casefold(),
        activity["source"],
        activity["source_id"],
    )


def collect_meetings(
    db: Session,
    start_date: date,
    end_date: date,
):
    start = day_start(start_date)

    end = day_start(
        end_date + timedelta(days=1)
    )

    statement = (
        select(
            BusinessMeeting.id,
            BusinessMeeting.title,
            BusinessMeeting.meeting_type,
            BusinessMeeting.starts_at,
            BusinessMeeting.ends_at,
            BusinessMeeting.status,
            BusinessMeeting.location,

            User.full_name.label("organizer_name"),

            Client.company.label("client_company"),
            Client.name.label("client_name"),
        )
        .select_from(BusinessMeeting)
        .outerjoin(
            User,
            User.id == BusinessMeeting.organizer_id,
        )
        .outerjoin(
            Client,
            Client.id == BusinessMeeting.client_id,
        )
        .where(
            BusinessMeeting.starts_at < end,
            BusinessMeeting.ends_at > start,
        )
        .order_by(
            BusinessMeeting.starts_at,
            BusinessMeeting.id,
        )
    )

    result = []

    for row in db.execute(statement).mappings():
        starts_at = row["starts_at"].astimezone(IST)
        ends_at = row["ends_at"].astimezone(IST)

        details = [
            "Organizer: "
            + (row["organizer_name"] or "Not specified")
        ]

        client = (
            row["client_company"]
            or row["client_name"]
        )

        if client:
            details.append(f"Client: {client}")

        if row["location"]:
            details.append(
                f"Location: {row['location']}"
            )

        activity_date = max(
            starts_at.date(),
            start_date,
        )

        scheduled_time = (
            starts_at.time()
            if starts_at.date() >= start_date
            else time.min
        )

        result.append(
            {
                "source": "meeting",
                "source_id": row["id"],

                "title": row["title"],
                "category": row["meeting_type"],

                "activity_date": activity_date,
                "scheduled_time": scheduled_time,

                "starts_at": starts_at,
                "ends_at": ends_at,

                "description": " | ".join(details),

                "status": row["status"],
            }
        )

    return result


# Calendar and automatic activity aggregation.

@router.get(
    "/calendar",
    response_model=PlannerCalendarResponse,
)
def planner_calendar(
    response: Response,

    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),

    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=250),

    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    response.headers["Cache-Control"] = "no-store"

    today = current_time().date()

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

    if (end_date - start_date).days >= 31:
        raise HTTPException(
            status_code=422,
            detail="Select a maximum of 31 calendar days.",
        )

    activities = []

    # 1. Automatic meetings.
    # These records remain in the Meeting Scheduler.

    activities.extend(
        collect_meetings(
            db,
            start_date,
            end_date,
        )
    )

    # Today's meetings always appear independently
    # of the selected calendar date range.

    today_meetings = collect_meetings(
        db,
        today,
        today,
    )

    # 2. Manually created Admin activities.

    manual_plans = db.scalars(
        select(AdminPlanItem).where(
            AdminPlanItem.plan_date >= start_date,
            AdminPlanItem.plan_date <= end_date,
        )
    ).all()

    activities.extend(
        manual_activity(plan)
        for plan in manual_plans
    )

    # 3. Automatic client follow-ups.
    # Only the stored follow-up date is used;
    # client contact details are not necessary here.

    client_rows = db.execute(
        select(
            Client.id,
            Client.name,
            Client.company,
            Client.follow_up_date,
            Client.status,
        )
        .where(
            Client.follow_up_date >= start_date,
            Client.follow_up_date <= end_date,
        )
    ).all()

    for client in client_rows:
        name = client.company or client.name

        activities.append(
            {
                "source": "client_followup",
                "source_id": str(client.id),

                "title": f"Follow up: {name}",
                "category": "client_follow_up",

                "activity_date": client.follow_up_date,

                "description": (
                    f"Client status: {client.status}"
                ),

                "status": "scheduled",
            }
        )

    # 4. Automatic employee joining dates.
    # A recorded joining date does not prove onboarding
    # has been completed.

    joining_rows = db.execute(
        select(
            User.id,
            User.full_name,
            EmployeeProfile.joining_date,
            EmployeeProfile.designation,
            EmployeeProfile.department,
        )
        .join(
            EmployeeProfile,
            EmployeeProfile.user_id == User.id,
        )
        .where(
            User.is_active.is_(True),
            EmployeeProfile.joining_date >= start_date,
            EmployeeProfile.joining_date <= end_date,
        )
    ).all()

    for employee in joining_rows:
        details = " | ".join(
            value
            for value in [
                employee.designation,
                employee.department,
            ]
            if value
        )

        activities.append(
            {
                "source": "employee_joining",
                "source_id": employee.id,

                "title": f"Joining date: {employee.full_name}",
                "category": "onboarding",

                "activity_date": employee.joining_date,

                "description": details or None,

                "status": "scheduled",
            }
        )

    # 5. Automatic project task deadlines.

    task_rows = db.execute(
        select(
            Task.id,
            Task.title,
            Task.due_date,
            Task.priority,
            Task.status,

            Project.name.label("project_name"),

            User.full_name.label("assignee_name"),
        )
        .select_from(Task)
        .join(
            Project,
            Project.id == Task.project_id,
        )
        .outerjoin(
            User,
            User.id == Task.assigned_to,
        )
        .where(
            Task.due_date >= start_date,
            Task.due_date <= end_date,
        )
    ).mappings().all()

    for task in task_rows:
        activities.append(
            {
                "source": "task_deadline",
                "source_id": task["id"],

                "title": task["title"],
                "category": "task_deadline",

                "activity_date": task["due_date"],

                "description": (
                    f"Project: {task['project_name']} | "
                    f"Assigned to: "
                    f"{task['assignee_name'] or 'Unassigned'}"
                ),

                "status": task["status"],
                "priority": task["priority"],
            }
        )

    # 6. Private to-do privacy.
    # Even Admin may retrieve ONLY their own to-dos.

    todos = db.execute(
        select(
            PersonalTodo.id,
            PersonalTodo.title,
            PersonalTodo.due_date,
            PersonalTodo.priority,
            PersonalTodo.status,
        )
        .where(
            PersonalTodo.owner_id == current_user.id,
            PersonalTodo.due_date >= start_date,
            PersonalTodo.due_date <= end_date,
        )
    ).all()

    for todo in todos:
        activities.append(
            {
                "source": "personal_todo",
                "source_id": todo.id,

                "title": todo.title,
                "category": "personal_todo",

                "activity_date": todo.due_date,

                "status": todo.status,
                "priority": todo.priority,
            }
        )

    overdue_manual_count = db.scalar(
        select(func.count(AdminPlanItem.id))
        .where(
            AdminPlanItem.plan_date < today,
            AdminPlanItem.status == "pending",
        )
    ) or 0

    from app.routes.business_operations import collect_hr_schedule

    activities.extend(collect_hr_schedule(db, start_date, end_date))

    activities.sort(key=activity_sort_key)
    today_meetings.sort(key=activity_sort_key)

    total = len(activities)

    return {
        "today": today,
        "start_date": start_date,
        "end_date": end_date,

        "today_meetings": today_meetings,

        "activities": activities[skip:skip + limit],

        "overdue_manual_count": overdue_manual_count,

        "total": total,
        "skip": skip,
        "limit": limit,
    }


# Create a manual business plan.

@router.post(
    "/items",
    response_model=AdminPlanResponse,
    status_code=201,
)
def create_plan(
    payload: AdminPlanCreate,
    response: Response,

    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    response.headers["Cache-Control"] = "no-store"

    plan = AdminPlanItem(
        **payload.model_dump(),

        created_by=current_user.id,
        updated_by=current_user.id,

        status="pending",
        version=1,
    )

    db.add(plan)

    return save_plan(db, plan)


# Retrieve a manual plan.

@router.get(
    "/items/{plan_id}",
    response_model=AdminPlanResponse,
)
def read_plan(
    plan_id: UUID,
    response: Response,

    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    response.headers["Cache-Control"] = "no-store"

    return get_plan(db, plan_id)


# Edit an existing pending manual plan.

@router.patch(
    "/items/{plan_id}",
    response_model=AdminPlanResponse,
)
def update_plan(
    plan_id: UUID,
    payload: AdminPlanUpdate,
    response: Response,

    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    response.headers["Cache-Control"] = "no-store"

    plan = get_plan(
        db,
        plan_id,
        lock=True,
    )

    check_version(plan, payload.version)

    if plan.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Reopen this plan before editing it.",
        )

    for key, value in payload.model_dump(
        exclude={"version"}
    ).items():
        setattr(plan, key, value)

    plan.updated_by = current_user.id
    plan.updated_at = current_time()
    plan.version += 1

    return save_plan(db, plan)


# Complete, cancel or reopen a manual plan.

@router.patch(
    "/items/{plan_id}/status",
    response_model=AdminPlanResponse,
)
def change_plan_status(
    plan_id: UUID,
    payload: AdminPlanStatusUpdate,
    response: Response,

    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    response.headers["Cache-Control"] = "no-store"

    plan = get_plan(
        db,
        plan_id,
        lock=True,
    )

    check_version(plan, payload.version)

    if plan.status == payload.status:
        db.commit()
        db.refresh(plan)
        return plan

    if (
        plan.status != "pending"
        and payload.status != "pending"
    ):
        raise HTTPException(
            status_code=409,
            detail="Reopen this plan before changing its status.",
        )

    plan.status = payload.status

    if payload.status == "completed":
        plan.completed_at = current_time()
    else:
        plan.completed_at = None

    plan.updated_by = current_user.id
    plan.updated_at = current_time()
    plan.version += 1

    return save_plan(db, plan)

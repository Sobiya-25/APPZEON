import logging
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import TaskSubmission
from app.schemas.task import (
    TaskSubmissionRequest,
    TaskSubmissionResponse,
)
from app.models.entities import (
    ActivityLog,
    Notification,
    Project,
    ProjectMember,
    Task,
    User,
)
from app.routes.auth import get_current_user
from app.schemas.task import (
    TaskAdminVerificationRequest,
    TaskAdminVerificationHistoryEntry,
)
from app.schemas.task import (
    TaskCreateRequest,
    TaskDescriptionDraftRequest,
    TaskDescriptionDraftResponse,
    TaskResponse,
    TaskUpdateRequest,
)
from app.services.ai_service import (
    AIServiceError,
    AIRateLimitError,
    generate_task_description,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/tasks",
    tags=["Task Management"],
)

VALID_PRIORITIES = {
    "low",
    "medium",
    "high",
    "critical",
}

VALID_STATUSES = {
    "pending",
    "in_progress",
    "in_review",
    "completed",
}


# ---------------------------------------------------------
# ROLE PERMISSIONS
# ---------------------------------------------------------

def require_project_manager(user: User):
    if user.role != "project_manager":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Project Managers can manage tasks.",
        )


def require_task_view_access(user: User):
    if user.role not in {
        "admin",
        "project_manager",
        "developer",
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view tasks.",
        )


# ---------------------------------------------------------
# ACTIVITY LOG
# ---------------------------------------------------------

def log_task_activity(
    db: Session,
    user_id: str,
    action: str,
    task: Task,
    details: str,
):
    db.add(
        ActivityLog(
            user_id=user_id,
            action=action,
            entity_type="task",
            entity_id=task.id,
            details=details,
        )
    )


# ---------------------------------------------------------
# TASK NOTIFICATIONS
# Add to the current transaction; the calling route commits.
# ---------------------------------------------------------

def add_task_notification(
    db: Session,
    task: Task,
    sender: User,
    recipient_id: str,
    expected_role: str,
    notification_type: str,
    title: str,
    message: str,
) -> None:
    recipient = db.get(User, recipient_id)

    if (
        recipient is None
        or not recipient.is_active
        or recipient.role != expected_role
        or recipient.id == sender.id
    ):
        return

    db.add(
        Notification(
            recipient_id=recipient.id,
            sender_id=sender.id,
            project_id=task.project_id,
            task_id=task.id,
            notification_type=notification_type,
            title=title,
            message=message,
        )
    )


def notify_project_manager(
    db: Session,
    task: Task,
    sender: User,
    notification_type: str,
    title: str,
    message: str,
) -> None:
    project = db.get(Project, task.project_id)

    if project is not None:
        add_task_notification(
            db,
            task,
            sender,
            project.manager_id,
            "project_manager",
            notification_type,
            title,
            message,
        )


def notify_assigned_developer(
    db: Session,
    task: Task,
    sender: User,
    notification_type: str,
    title: str,
    message: str,
) -> None:
    add_task_notification(
        db,
        task,
        sender,
        task.assigned_to,
        "developer",
        notification_type,
        title,
        message,
    )


# ---------------------------------------------------------
# TASK RESPONSE
# ---------------------------------------------------------

def task_to_response(
    db: Session,
    task: Task,
) -> TaskResponse:

    today = date.today()

    assignee = db.get(
        User,
        task.assigned_to,
    )

    return TaskResponse(
        id=task.id,
        project_id=task.project_id,
        title=task.title,
        description=task.description or "",
        assigned_to=task.assigned_to,
        assigned_to_name=(
            assignee.full_name
            if assignee
            else "Unknown Developer"
        ),
        assigned_to_email=(
            assignee.email
            if assignee
            else ""
        ),
        created_by=task.created_by,
        priority=task.priority,
        status=task.status,
        start_date=task.start_date,
        due_date=task.due_date,
        submitted_for_review=task.submitted_for_review,
        progress=task.progress,
        admin_verification_status=task.admin_verification_status,
        admin_verification_version=task.admin_verification_version,
        admin_reviewed_by=task.admin_reviewed_by,
        admin_reviewed_name=(
            get_user_name(db, task.admin_reviewed_by)
            if task.admin_reviewed_by else None
        ),
        admin_reviewed_at=task.admin_reviewed_at,
        admin_review_note=task.admin_review_note,
        created_at=task.created_at,
        updated_at=task.updated_at,
        is_overdue=(
            task.due_date is not None
            and task.due_date < today
            and task.status != "completed"
        ),
    )


# ---------------------------------------------------------
# PROJECT ACCESS
# Project Manager: assigned projects only.
# Developer: projects where they are members.
# ---------------------------------------------------------

def get_project_for_user(
    db: Session,
    project_id: str,
    user: User,
) -> Project:

    project = db.get(
        Project,
        project_id,
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    if (
        user.role == "project_manager"
        and project.manager_id == user.id
    ):
        return project

    if user.role == "developer":

        membership = db.scalar(
            select(ProjectMember).where(
                ProjectMember.project_id == project.id,
                ProjectMember.developer_id == user.id,
            )
        )

        if membership:
            return project

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Project not found.",
    )


# ---------------------------------------------------------
# VALIDATE DEVELOPER AND ADD PROJECT MEMBERSHIP
# ---------------------------------------------------------

def validate_and_add_project_member(
    db: Session,
    project_id: str,
    developer_id: str,
):

    developer = db.get(
        User,
        developer_id,
    )

    if (
        developer is None
        or not developer.is_active
        or developer.role != "developer"
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Assigned user must be an active Developer.",
        )

    membership = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.developer_id == developer_id,
        )
    )

    if membership is None:
        db.add(
            ProjectMember(
                project_id=project_id,
                developer_id=developer_id,
            )
        )

        db.flush()

    return developer


# ---------------------------------------------------------
# TASK ACCESS
#
# Admin: View all tasks (READ ONLY).
# Project Manager: Tasks in assigned projects.
# Developer: Own assigned tasks only.
# ---------------------------------------------------------

def require_no_open_task_timer(db: Session, task_id: str):
    from app.models.entities import TaskTimeSession

    session_id = db.scalar(
        select(TaskTimeSession.id)
        .where(
            TaskTimeSession.task_id == task_id,
            TaskTimeSession.stopped_at.is_(None),
        )
        .limit(1)
    )

    if session_id is not None:
        raise HTTPException(
            status_code=409,
            detail="Stop the open task timer before continuing.",
        )


def get_task_for_user(
    db: Session,
    task_id: str,
    user: User,
    *,
    for_update: bool = False,
) -> Task:

    require_task_view_access(user)

    task = db.get(
        Task,
        task_id,
        with_for_update=for_update,
    )

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )

    # Admin can view every task but cannot modify it.
    if user.role == "admin":
        return task

    if user.role == "project_manager":

        project = db.get(
            Project,
            task.project_id,
        )

        if (
            project is not None
            and project.manager_id == user.id
        ):
            return task

    elif user.role == "developer":

        if task.assigned_to == user.id:
            return task

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Task not found.",
    )


# ---------------------------------------------------------
# TASK DATE VALIDATION
# ---------------------------------------------------------

def validate_task_dates(
    start_date: date | None,
    due_date: date | None,
):

    if (
        start_date is not None
        and due_date is not None
        and due_date < start_date
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Due date cannot be earlier than start date.",
        )


# ---------------------------------------------------------
# USER NAME HELPER
# ---------------------------------------------------------

def get_user_name(
    db: Session,
    user_id: str | None,
) -> str:

    if not user_id:
        return "Unassigned"

    user = db.get(
        User,
        user_id,
    )

    return (
        user.full_name
        if user
        else "Unknown User"
    )


# ---------------------------------------------------------
# LIST TASKS
#
# Admin: All tasks (READ ONLY).
# Project Manager: Tasks from assigned projects.
# Developer: Own assigned tasks.
# ---------------------------------------------------------

@router.get(
    "/",
    response_model=list[TaskResponse],
)
def list_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    project_id: str | None = None,
    assigned_to: str | None = None,
    task_status: str | None = Query(
        default=None,
        alias="status",
    ),
    priority: str | None = None,
    overdue: bool | None = None,
    sort_by_due_date: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    require_task_view_access(current_user)

    query = select(Task)

    # Admin can see all task records.
    if current_user.role == "admin":
        pass

    elif current_user.role == "project_manager":

        query = query.join(
            Project,
            Project.id == Task.project_id,
        ).where(
            Project.manager_id == current_user.id
        )

    elif current_user.role == "developer":

        query = query.where(
            Task.assigned_to == current_user.id
        )

    if project_id:
        query = query.where(
            Task.project_id == project_id
        )

    if assigned_to:

        if (
            current_user.role == "developer"
            and assigned_to != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own tasks.",
            )

        query = query.where(
            Task.assigned_to == assigned_to
        )

    if search and search.strip():

        query = query.where(
            Task.title.ilike(
                f"%{search.strip()}%"
            )
        )

    if task_status:

        if task_status not in VALID_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid task status.",
            )

        query = query.where(
            Task.status == task_status
        )

    if priority:

        if priority not in VALID_PRIORITIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid task priority.",
            )

        query = query.where(
            Task.priority == priority
        )

    if overdue is True:

        query = query.where(
            Task.due_date < date.today(),
            Task.status != "completed",
        )

    elif overdue is False:

        query = query.where(
            (Task.due_date >= date.today())
            | (Task.due_date.is_(None))
            | (Task.status == "completed")
        )

    if sort_by_due_date:

        query = query.order_by(
            Task.due_date.asc().nullslast()
        )

    else:

        query = query.order_by(
            Task.created_at.desc()
        )

    tasks = db.scalars(
        query.offset(skip).limit(limit)
    ).all()

    return [
        task_to_response(db, task)
        for task in tasks
    ]


# ---------------------------------------------------------
# CREATE TASK
# Project Manager only.
# ---------------------------------------------------------

@router.post(
    "/",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    data: TaskCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        require_project_manager(current_user)

        project = get_project_for_user(
            db,
            data.project_id,
            current_user,
        )

        validate_task_dates(
            data.start_date,
            data.due_date,
        )

        if data.priority not in VALID_PRIORITIES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid task priority.",
            )

        developer = validate_and_add_project_member(
            db,
            project.id,
            data.assigned_to,
        )

        task = Task(
            project_id=project.id,
            title=data.title,
            description=data.description,
            assigned_to=developer.id,
            created_by=current_user.id,
            priority=data.priority,
            status="pending",
            start_date=data.start_date,
            due_date=data.due_date,
            submitted_for_review=False,
            progress=0,
        )

        db.add(task)
        db.flush()

        log_task_activity(
            db,
            current_user.id,
            "task_created",
            task,
            (
                f"Created task '{task.title}' "
                f"and assigned it to {developer.full_name}."
            ),
        )

        notify_assigned_developer(
            db,
            task,
            current_user,
            "task_assigned",
            "New task assigned",
            f"{current_user.full_name} assigned '{task.title}' "
            f"to you in project '{project.name}'.",
        )

        db.commit()
        db.refresh(task)

        return task_to_response(
            db,
            task,
        )

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while creating task."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating task.",
        ) from exc


# ---------------------------------------------------------
# GET SINGLE TASK
# Admin: All tasks (READ ONLY).
# Project Manager: Assigned project tasks.
# Developer: Own assigned tasks.
# ---------------------------------------------------------

@router.get(
    "/{task_id}",
    response_model=TaskResponse,
)
def get_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    task = get_task_for_user(
        db,
        task_id,
        current_user,
    )

    return task_to_response(
        db,
        task,
    )


# ---------------------------------------------------------
# UPDATE TASK
#
# Admin: Forbidden.
# Project Manager: Manage task details and review outcome.
# Developer: Update own task status and progress only.
# ---------------------------------------------------------

@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
)
def update_task(
    task_id: str,
    data: TaskUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        # Admin can pass the read check but is rejected
        # before any task modification takes place.
        if current_user.role == "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin has read-only access to tasks.",
            )

        task = get_task_for_user(
            db,
            task_id,
            current_user,
            for_update=True,
        )

        if (
            (
                "assigned_to" in data.model_fields_set
                and data.assigned_to is not None
                and data.assigned_to != task.assigned_to
            )
            or (
                "status" in data.model_fields_set
                and data.status is not None
                and data.status != task.status
                and data.status != "in_progress"
            )
        ):
            require_no_open_task_timer(db, task.id)

        fields = data.model_fields_set

        if not fields:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide at least one field to update.",
            )

        old_status = task.status
        old_progress = task.progress
        old_priority = task.priority
        old_assigned_to = task.assigned_to
        old_title = task.title

        # ---------------------------------------------
        # DEVELOPER UPDATE
        # ---------------------------------------------

        if current_user.role == "developer":

            allowed_fields = {
                "status",
                "progress",
            }

            if not fields.issubset(allowed_fields):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        "Developers can only update "
                        "their task status and progress."
                    ),
                )

            if task.status == "completed":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Completed tasks cannot be changed by Developers.",
                )

            if task.status == "in_review":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "This task is awaiting Project Manager review. "
                        "Wait for the review decision before updating it."
                    ),
                )

            if (
                "status" in fields
                and data.status not in {
                    "pending",
                    "in_progress",
                }
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        "Developers can set status to Pending "
                        "or In Progress. Use Submit for Review "
                        "to submit a task."
                    ),
                )

            if (
                "progress" in fields
                and data.progress is not None
            ):
                task.progress = data.progress

            if (
                "status" in fields
                and data.status is not None
            ):
                task.status = data.status

        # ---------------------------------------------
        # PROJECT MANAGER UPDATE
        # ---------------------------------------------

        elif current_user.role == "project_manager":

            require_project_manager(current_user)

            if task.status == "completed":
                raise HTTPException(
                    status_code=409,
                    detail="PM-approved tasks are locked for admin verification.",
                )

            if task.status == "in_review" and fields != {"status"}:
                raise HTTPException(
                    status_code=409,
                    detail="Return submitted work for changes before editing.",
                )

            if (
                data.status == "completed"
                and (
                    task.status != "in_review"
                    or not task.submitted_for_review
                )
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Developer submission is required before PM approval.",
                )

            if (
                data.status == "in_review"
                and task.status != "in_review"
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Only developers can submit work for review.",
                )

            if "assigned_to" in fields:

                if not data.assigned_to:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Assigned Developer cannot be empty.",
                    )

                validate_and_add_project_member(
                    db,
                    task.project_id,
                    data.assigned_to,
                )

            if (
                "priority" in fields
                and data.priority not in VALID_PRIORITIES
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Invalid task priority.",
                )

            if (
                "status" in fields
                and data.status not in VALID_STATUSES
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Invalid task status.",
                )

            new_start = (
                data.start_date
                if "start_date" in fields
                else task.start_date
            )

            new_due = (
                data.due_date
                if "due_date" in fields
                else task.due_date
            )

            validate_task_dates(
                new_start,
                new_due,
            )

            editable_fields = (
                "title",
                "description",
                "assigned_to",
                "priority",
                "status",
                "start_date",
                "due_date",
                "progress",
            )

            for field in editable_fields:

                if field in fields:

                    value = getattr(
                        data,
                        field,
                    )

                    if field == "description" and value is None:
                        value = ""

                    if value is not None:
                        setattr(
                            task,
                            field,
                            value,
                        )

            if task.status == "completed":
                task.progress = 100
                task.submitted_for_review = False

                task.admin_verification_status = "awaiting_verification"
                task.admin_verification_version += 1
                task.admin_reviewed_by = None
                task.admin_reviewed_at = None
                task.admin_review_note = None

                log_task_activity(
                    db,
                    current_user.id,
                    "task_admin_verification_requested",
                    task,
                    (
                        f"Requested admin verification for '{task.title}', "
                        f"round {task.admin_verification_version}."
                    ),
                )

                admin_ids = db.scalars(
                    select(User.id).where(
                        User.role == "admin",
                        User.is_active.is_(True),
                    )
                ).all()

                for admin_id in admin_ids:
                    add_task_notification(
                        db,
                        task,
                        current_user,
                        admin_id,
                        "admin",
                        "review_feedback",
                        "Task awaiting final verification",
                        (
                            f"{current_user.full_name} approved "
                            f"'{task.title}'. Admin verification required."
                        ),
                    )

            elif task.status != "in_review":
                task.submitted_for_review = False

            elif task.status == "in_review":
                task.submitted_for_review = True

        else:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to update tasks.",
            )

        task.updated_at = datetime.now(timezone.utc)

        # ---------------------------------------------
        # ACTIVITY HISTORY
        # ---------------------------------------------

        changes = []

        if old_title != task.title:
            changes.append(
                f"Title changed from '{old_title}' to '{task.title}'"
            )

        if old_status != task.status:
            changes.append(
                f"Status changed from '{old_status}' to '{task.status}'"
            )

        if old_priority != task.priority:
            changes.append(
                f"Priority changed from '{old_priority}' to '{task.priority}'"
            )

        if old_assigned_to != task.assigned_to:

            old_name = get_user_name(
                db,
                old_assigned_to,
            )

            new_name = get_user_name(
                db,
                task.assigned_to,
            )

            changes.append(
                f"Developer reassigned from {old_name} to {new_name}"
            )

        other_fields = fields - {
            "title",
            "status",
            "priority",
            "assigned_to",
        }

        if other_fields:
            changes.append(
                "Updated fields: "
                + ", ".join(sorted(other_fields))
            )

        details = (
            "; ".join(changes)
            if changes
            else f"Updated task '{task.title}'."
        )

        log_task_activity(
            db,
            current_user.id,
            "task_updated",
            task,
            details,
        )

        # Developer updates notify only the responsible project manager.
        if current_user.role == "developer" and (
            old_progress != task.progress
            or old_status != task.status
        ):
            notify_project_manager(
                db,
                task,
                current_user,
                "task_progress",
                "Task progress updated",
                f"{current_user.full_name} updated '{task.title}' "
                f"to {task.progress}% "
                f"(status: {task.status.replace('_', ' ')}).",
            )

        # A reassignment goes to the new developer, not the previous one.
        elif current_user.role == "project_manager":
            if old_assigned_to != task.assigned_to:
                notify_assigned_developer(
                    db,
                    task,
                    current_user,
                    "task_assigned",
                    "Task assigned to you",
                    f"{current_user.full_name} assigned '{task.title}' to you.",
                )
            elif old_status == "in_review" and task.status == "completed":
                notify_assigned_developer(
                    db,
                    task,
                    current_user,
                    "review_feedback",
                    "Task approved",
                    f"{current_user.full_name} approved '{task.title}'.",
                )
            elif (
                old_status == "in_review"
                and task.status in {"pending", "in_progress"}
            ):
                notify_assigned_developer(
                    db,
                    task,
                    current_user,
                    "review_feedback",
                    "Task returned for further work",
                    f"{current_user.full_name} returned '{task.title}' "
                    f"to {task.status.replace('_', ' ')}.",
                )

        db.commit()
        db.refresh(task)

        return task_to_response(
            db,
            task,
        )

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while updating task."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating task.",
        ) from exc


# ---------------------------------------------------------
# SUBMIT TASK FOR REVIEW
# Developer only.
# ---------------------------------------------------------

@router.post(
    "/{task_id}/submit-review",
    response_model=TaskResponse,
)
def submit_task_for_review(
    task_id: str,
    data: TaskSubmissionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        if current_user.role != "developer":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Developers can submit tasks for review.",
            )

        task = get_task_for_user(
            db,
            task_id,
            current_user,
            for_update=True,
        )

        require_no_open_task_timer(db, task.id)

        if task.status == "completed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Completed tasks cannot be submitted again.",
            )

        if task.status == "in_review":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This task has already been submitted for review.",
            )

        db.add(
            TaskSubmission(
                task_id=task.id,
                submitted_by=current_user.id,
                submitted_by_name=current_user.full_name,
                completion_description=data.completion_description,
                github_repo_url=data.github_repo_url,
                branch_name=data.branch_name,
                github_pr_url=data.github_pr_url,
                testing_notes=data.testing_notes,
            )
        )

        task.status = "in_review"
        task.submitted_for_review = True
        task.updated_at = datetime.now(timezone.utc)

        log_task_activity(
            db,
            current_user.id,
            "task_submitted_for_review",
            task,
            f"Submitted task '{task.title}' for review.",
        )

        notify_project_manager(
            db,
            task,
            current_user,
            "task_review",
            "Task submitted for review",
            f"{current_user.full_name} submitted '{task.title}' for review.",
        )

        db.commit()
        db.refresh(task)

        return task_to_response(
            db,
            task,
        )

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while submitting task for review."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while submitting task for review.",
        ) from exc


# ---------------------------------------------------------
# DELETE TASK
# Project Manager only.
# ---------------------------------------------------------

@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        require_project_manager(current_user)

        task = get_task_for_user(
            db,
            task_id,
            current_user,
            for_update=True,
        )

        require_no_open_task_timer(db, task.id)

        if (
            task.status == "completed"
            or task.admin_verification_version > 0
        ):
            raise HTTPException(
                status_code=409,
                detail="Tasks with verification history cannot be deleted.",
            )

        log_task_activity(
            db,
            current_user.id,
            "task_deleted",
            task,
            f"Deleted task '{task.title}'.",
        )

        db.delete(task)
        db.commit()

        return None

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while deleting task."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting task.",
        ) from exc


# ---------------------------------------------------------
# AI TASK DESCRIPTION GENERATOR
# Project Manager only. Does not create a task.
# ---------------------------------------------------------

@router.post(
    "/description-draft",
    response_model=TaskDescriptionDraftResponse,
)
def create_task_description_draft(
    data: TaskDescriptionDraftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_manager(current_user)

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive account.",
        )

    db.rollback()

    try:
        draft = generate_task_description(data.title)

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

    return TaskDescriptionDraftResponse(
        title=data.title,
        draft=draft,
    )

@router.patch(
    "/{task_id}/admin-verification",
    response_model=TaskResponse,
)
def review_admin_verification(
    task_id: str,
    data: TaskAdminVerificationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin" or not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Only active admins can perform final verification.",
        )

    try:
        task = get_task_for_user(
            db,
            task_id,
            current_user,
            for_update=True,
        )

        if (
            task.status != "completed"
            or task.admin_verification_status != "awaiting_verification"
        ):
            raise HTTPException(
                status_code=409,
                detail="Task is not awaiting admin verification.",
            )

        if task.admin_verification_version != data.version:
            raise HTTPException(
                status_code=409,
                detail="Verification request is outdated. Refresh the task.",
            )

        now = datetime.now(timezone.utc)

        task.admin_verification_status = data.decision
        task.admin_reviewed_by = current_user.id
        task.admin_reviewed_at = now
        task.admin_review_note = data.review_note or None
        task.updated_at = now

        if data.decision == "verified":
            action = "task_admin_verified"
            title = "Task verified by admin"
            message = f"'{task.title}' passed final admin verification."

        else:
            action = "task_admin_changes_requested"
            title = "Admin requested corrections"

            task.status = "in_progress"
            task.submitted_for_review = False

            message = (
                f"'{task.title}' requires corrections "
                "and has been returned to In Progress."
            )

        if data.review_note:
            message += f" Remarks: {data.review_note}"

        log_task_activity(
            db,
            current_user.id,
            action,
            task,
            f"Round {task.admin_verification_version}: {message}",
        )

        notify_project_manager(
            db,
            task,
            current_user,
            "review_feedback",
            title,
            message,
        )

        notify_assigned_developer(
            db,
            task,
            current_user,
            "review_feedback",
            title,
            message,
        )

        db.commit()
        db.refresh(task)

        return task_to_response(db, task)

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Admin verification failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to save admin verification.",
        ) from exc

@router.get(
    "/{task_id}/admin-verification/history",
    response_model=list[TaskAdminVerificationHistoryEntry],
)
def get_admin_verification_history(
    task_id: str,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = get_task_for_user(db, task_id, current_user)

    rows = db.execute(
        select(ActivityLog, User.full_name)
        .outerjoin(User, User.id == ActivityLog.user_id)
        .where(
            ActivityLog.entity_type == "task",
            ActivityLog.entity_id == task.id,
            ActivityLog.action.in_([
                "task_admin_verification_requested",
                "task_admin_verified",
                "task_admin_changes_requested",
            ]),
        )
        .order_by(
            ActivityLog.created_at.desc(),
            ActivityLog.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    return [
        TaskAdminVerificationHistoryEntry(
            id=activity.id,
            action=activity.action,
            reviewer_name=reviewer_name,
            details=activity.details,
            created_at=activity.created_at,
        )
        for activity, reviewer_name in rows
    ]

@router.get(
    "/admin-verification/queue",
    response_model=list[TaskResponse],
)
def list_admin_verification_queue(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin" or not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Only admins can access the final verification queue.",
        )

    statement = (
        select(Task)
        .where(
            Task.status == "completed",
            Task.admin_verification_status == "awaiting_verification",
        )
        .order_by(
            Task.updated_at.asc(),
            Task.id.asc(),
        )
        .offset(skip)
        .limit(limit)
    )

    pending_tasks = db.scalars(statement).all()

    return [
        task_to_response(db, task)
        for task in pending_tasks
    ]


# ---------------------------------------------------------
# TASK SUBMISSION HISTORY
# Accessible Admin, Project Manager and Developer.
# ---------------------------------------------------------

@router.get(
    "/{task_id}/submissions",
    response_model=list[TaskSubmissionResponse],
)
def get_task_submissions(
    task_id: str,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = get_task_for_user(
        db,
        task_id,
        current_user,
    )

    submissions = db.scalars(
        select(TaskSubmission)
        .where(TaskSubmission.task_id == task.id)
        .order_by(
            TaskSubmission.created_at.desc(),
            TaskSubmission.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    return submissions

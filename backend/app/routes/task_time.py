from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import (
    BigInteger,
    DateTime,
    case,
    cast,
    func,
    literal,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Project, Task, TaskTimeSession, User
from app.routes.auth import get_current_user
from app.routes.tasks import get_task_for_user, log_task_activity

from app.schemas.task_time import (
    ProjectTimeSummary,
    TaskEstimateRequest,
    TaskTimeSessionResponse,
    TaskTimeSummary,
    TimerTransitionRequest,
)


router = APIRouter(
    prefix="/api/task-time",
    tags=["Task Time Tracking"],
)


def now_utc():
    return datetime.now(timezone.utc)


def require_active(user: User):
    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive account.",
        )


def require_developer(user: User):
    require_active(user)

    if user.role != "developer":
        raise HTTPException(
            status_code=403,
            detail="Only Developers can control their timers.",
        )


def require_manager(user: User):
    require_active(user)

    if user.role != "project_manager":
        raise HTTPException(
            status_code=403,
            detail="Only Project Managers can set estimates.",
        )


def elapsed_since(started_at, now):
    return max(
        0,
        (now - started_at) // timedelta(milliseconds=1),
    )


def session_response(session, task_title, developer_name, now):
    elapsed = session.accumulated_ms

    if session.status == "running" and session.running_since:
        elapsed += elapsed_since(session.running_since, now)

    return TaskTimeSessionResponse(
        id=session.id,
        task_id=session.task_id,
        task_title=task_title,
        developer_id=session.developer_id,
        developer_name=developer_name,
        status=session.status,
        accumulated_ms=session.accumulated_ms,
        elapsed_ms=elapsed,
        version=session.version,
        started_at=session.started_at,
        running_since=session.running_since,
        stopped_at=session.stopped_at,
        updated_at=session.updated_at,
        as_of=now,
    )


def commit_timer(db):
    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Timer conflict. Refresh and try again.",
        ) from exc


def duration_totals(now):
    running_ms = case(
        (
            TaskTimeSession.status == "running",
            cast(
                func.floor(
                    func.greatest(
                        0,
                        func.extract(
                            "epoch",
                            literal(
                                now,
                                type_=DateTime(timezone=True),
                            ) - TaskTimeSession.running_since,
                        ),
                    ) * 1000
                ),
                BigInteger,
            ),
        ),
        else_=0,
    )

    return (
        func.coalesce(
            func.sum(
                TaskTimeSession.accumulated_ms + running_ms
            ),
            0,
        ),
        func.coalesce(
            func.sum(
                case(
                    (
                        TaskTimeSession.status == "stopped",
                        TaskTimeSession.accumulated_ms,
                    ),
                    else_=0,
                )
            ),
            0,
        ),
    )


def task_summary(db, task, user):
    now = now_utc()

    filters = [
        TaskTimeSession.task_id == task.id
    ]

    if user.role == "developer":
        filters.append(
            TaskTimeSession.developer_id == user.id
        )

    tracked, stopped, count = db.execute(
        select(
            *duration_totals(now),
            func.count(TaskTimeSession.id),
        )
        .where(*filters)
    ).one()

    active = db.execute(
        select(TaskTimeSession, User.full_name)
        .join(User, User.id == TaskTimeSession.developer_id)
        .where(
            *filters,
            TaskTimeSession.stopped_at.is_(None),
        )
        .order_by(TaskTimeSession.started_at.desc())
        .limit(1)
    ).first()

    open_session = None

    if active:
        session, name = active

        open_session = session_response(
            session,
            task.title,
            name,
            now,
        )

    return TaskTimeSummary(
        task_id=task.id,
        estimated_minutes=task.estimated_minutes,
        tracked_ms=int(tracked),
        stopped_ms=int(stopped),
        session_count=count,
        open_session=open_session,
        as_of=now,
    )


@router.get(
    "/me/active",
    response_model=TaskTimeSessionResponse | None,
)
def get_active_timer(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_developer(current_user)

    row = db.execute(
        select(TaskTimeSession, Task.title)
        .join(Task, Task.id == TaskTimeSession.task_id)
        .where(
            TaskTimeSession.developer_id == current_user.id,
            TaskTimeSession.stopped_at.is_(None),
        )
    ).first()

    if row is None:
        return None

    session, title = row

    return session_response(
        session,
        title,
        current_user.full_name,
        now_utc(),
    )


@router.post(
    "/tasks/{task_id}/start",
    response_model=TaskTimeSessionResponse,
    status_code=201,
)
def start_timer(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_developer(current_user)

    task = get_task_for_user(
        db,
        task_id,
        current_user,
        for_update=True,
    )

    if task.status != "in_progress":
        raise HTTPException(
            status_code=409,
            detail="Move the task to In Progress before starting.",
        )

    active = db.scalar(
        select(TaskTimeSession.id).where(
            TaskTimeSession.developer_id == current_user.id,
            TaskTimeSession.stopped_at.is_(None),
        )
    )

    if active is not None:
        raise HTTPException(
            status_code=409,
            detail="Stop your existing timer before starting another.",
        )

    now = now_utc()
    title = task.title
    developer_name = current_user.full_name

    session = TaskTimeSession(
        task_id=task.id,
        developer_id=current_user.id,
        status="running",
        accumulated_ms=0,
        version=1,
        started_at=now,
        running_since=now,
        updated_at=now,
    )

    db.add(session)

    log_task_activity(
        db,
        current_user.id,
        "task_timer_started",
        task,
        "Started tracking task time.",
    )

    commit_timer(db)
    db.refresh(session)

    return session_response(
        session,
        title,
        developer_name,
        now_utc(),
    )


@router.post(
    "/sessions/{session_id}/{action}",
    response_model=TaskTimeSessionResponse,
)
def change_timer(
    session_id: str,
    action: Literal["pause", "resume", "stop"],
    data: TimerTransitionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_developer(current_user)

    task_id = db.scalar(
        select(TaskTimeSession.task_id).where(
            TaskTimeSession.id == session_id,
            TaskTimeSession.developer_id == current_user.id,
        )
    )

    if task_id is None:
        raise HTTPException(
            status_code=404,
            detail="Timer session not found.",
        )

    task = db.get(
        Task,
        task_id,
        with_for_update=True,
    )

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found.",
        )

    session = db.scalar(
        select(TaskTimeSession)
        .where(
            TaskTimeSession.id == session_id,
            TaskTimeSession.developer_id == current_user.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Timer session not found.",
        )

    if session.version != data.version:
        raise HTTPException(
            status_code=409,
            detail="Timer was updated. Refresh and retry.",
        )

    if session.status == "stopped":
        raise HTTPException(
            status_code=409,
            detail="This timer has already stopped.",
        )

    now = max(
        now_utc(),
        session.updated_at,
        session.started_at,
        session.running_since or session.started_at,
    )

    if action == "pause":
        if session.status != "running":
            raise HTTPException(
                status_code=409,
                detail="Only running timers can be paused.",
            )

        session.accumulated_ms += elapsed_since(
            session.running_since,
            now,
        )

        session.running_since = None
        session.status = "paused"
        activity = "task_timer_paused"
        details = "Paused task time tracking."

    elif action == "resume":
        if session.status != "paused":
            raise HTTPException(
                status_code=409,
                detail="Only paused timers can be resumed.",
            )

        if (
            task.assigned_to != current_user.id
            or task.status != "in_progress"
        ):
            raise HTTPException(
                status_code=409,
                detail="Task is no longer available for tracking.",
            )

        session.running_since = now
        session.status = "running"
        activity = "task_timer_resumed"
        details = "Resumed task time tracking."

    else:
        if session.status == "running":
            session.accumulated_ms += elapsed_since(
                session.running_since,
                now,
            )

        session.running_since = None
        session.stopped_at = now
        session.status = "stopped"
        activity = "task_timer_stopped"
        details = (
            "Stopped task time tracking. "
            f"Recorded {session.accumulated_ms // 1000} seconds."
        )

    session.version += 1
    session.updated_at = now

    title = task.title
    developer_name = current_user.full_name

    log_task_activity(
        db,
        current_user.id,
        activity,
        task,
        details,
    )

    commit_timer(db)
    db.refresh(session)

    return session_response(
        session,
        title,
        developer_name,
        now_utc(),
    )


@router.get(
    "/tasks/{task_id}/summary",
    response_model=TaskTimeSummary,
)
def get_task_time_summary(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_active(current_user)

    task = get_task_for_user(
        db, task_id, current_user
    )

    return task_summary(db, task, current_user)


@router.get(
    "/tasks/{task_id}/sessions",
    response_model=list[TaskTimeSessionResponse],
)
def get_task_time_sessions(
    task_id: str,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_active(current_user)

    task = get_task_for_user(
        db, task_id, current_user
    )

    query = (
        select(TaskTimeSession, User.full_name)
        .join(User, User.id == TaskTimeSession.developer_id)
        .where(TaskTimeSession.task_id == task.id)
    )

    if current_user.role == "developer":
        query = query.where(
            TaskTimeSession.developer_id == current_user.id
        )

    rows = db.execute(
        query.order_by(
            TaskTimeSession.started_at.desc(),
            TaskTimeSession.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    now = now_utc()

    return [
        session_response(session, task.title, name, now)
        for session, name in rows
    ]


@router.patch(
    "/tasks/{task_id}/estimate",
    response_model=TaskTimeSummary,
)
def update_task_estimate(
    task_id: str,
    data: TaskEstimateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_manager(current_user)

    task = get_task_for_user(
        db,
        task_id,
        current_user,
        for_update=True,
    )

    task.estimated_minutes = data.estimated_minutes

    log_task_activity(
        db,
        current_user.id,
        "task_estimate_updated",
        task,
        f"Task estimate updated to {data.estimated_minutes} minutes."
        if data.estimated_minutes is not None
        else "Task estimate removed.",
    )

    db.commit()
    db.refresh(task)

    return task_summary(db, task, current_user)


@router.get(
    "/projects/{project_id}/summary",
    response_model=ProjectTimeSummary,
)
def get_project_time_summary(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_active(current_user)

    if current_user.role not in {"admin", "project_manager"}:
        raise HTTPException(
            status_code=403,
            detail="Only Admins and Project Managers can view project time.",
        )

    project = db.get(Project, project_id)

    if project is None or (
        current_user.role == "project_manager"
        and project.manager_id != current_user.id
    ):
        raise HTTPException(
            status_code=404,
            detail="Project not found.",
        )

    task_count, estimated_count, estimated_minutes = db.execute(
        select(
            func.count(Task.id),
            func.count(Task.estimated_minutes),
            func.coalesce(
                func.sum(Task.estimated_minutes),
                0,
            ),
        )
        .where(Task.project_id == project.id)
    ).one()

    now = now_utc()

    tracked, stopped = db.execute(
        select(*duration_totals(now))
        .select_from(TaskTimeSession)
        .join(Task, Task.id == TaskTimeSession.task_id)
        .where(Task.project_id == project.id)
    ).one()

    return ProjectTimeSummary(
        project_id=project.id,
        project_name=project.name,
        task_count=task_count,
        estimated_task_count=estimated_count,
        total_estimated_minutes=int(estimated_minutes),
        tracked_ms=int(tracked),
        stopped_ms=int(stopped),
        as_of=now,
    )

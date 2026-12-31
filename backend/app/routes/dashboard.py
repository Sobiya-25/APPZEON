
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Project, ProjectMember, Task, User
from app.routes.auth import get_current_user
from app.routes.employee_performance import router as employee_performance_router

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard Analytics"],
)


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conditions = []

    if current_user.role == "project_manager":
        conditions.append(
            Task.project_id.in_(
                select(Project.id).where(
                    Project.manager_id == current_user.id
                )
            )
        )

        total_projects = db.scalar(
            select(func.count(Project.id)).where(
                Project.manager_id == current_user.id
            )
        ) or 0

    elif current_user.role == "developer":
        conditions.append(Task.assigned_to == current_user.id)

        total_projects = db.scalar(
            select(
                func.count(
                    func.distinct(ProjectMember.project_id)
                )
            ).where(
                ProjectMember.developer_id == current_user.id
            )
        ) or 0

    else:
        total_projects = db.scalar(
            select(func.count(Project.id))
        ) or 0

    def count_tasks(*extra_conditions):
        statement = select(func.count(Task.id)).where(
            *conditions,
            *extra_conditions,
        )
        return db.scalar(statement) or 0

    total_tasks = count_tasks()
    pending = count_tasks(Task.status == "pending")
    in_progress = count_tasks(Task.status == "in_progress")
    in_review = count_tasks(Task.status == "in_review")
    completed = count_tasks(Task.status == "completed")

    overdue = count_tasks(
        Task.due_date < date.today(),
        Task.status != "completed",
    )

    verified_tasks = count_tasks(
        Task.status == "completed",
        Task.admin_verification_status == "verified",
    )

    awaiting_verification_tasks = count_tasks(
        Task.status == "completed",
        Task.admin_verification_status == "awaiting_verification",
    )

    changes_requested_tasks = count_tasks(
        Task.admin_verification_status == "changes_requested",
    )

    verification_percentage = (
        round(verified_tasks * 100 / total_tasks, 2)
        if total_tasks else 0
    )

    completion = (
        round(completed * 100 / total_tasks, 2)
        if total_tasks else 0
    )

    status_rows = db.execute(
        select(Task.status, func.count(Task.id))
        .where(*conditions)
        .group_by(Task.status)
    ).all()

    priority_rows = db.execute(
        select(Task.priority, func.count(Task.id))
        .where(*conditions)
        .group_by(Task.priority)
    ).all()

    # Project-wise progress for admin and project managers.
    project_progress = []

    if current_user.role in {"admin", "project_manager"}:

        task_counts = (
            select(
                Task.project_id.label("project_id"),
                func.count(Task.id).label("total_tasks"),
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
                    Task.status == "completed"
                ).label("completed_tasks"),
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
                    Task.due_date < date.today(),
                    Task.status != "completed",
                ).label("overdue_tasks"),
            )
            .where(*conditions)
            .group_by(Task.project_id)
            .subquery()
        )

        statement = (
            select(
                Project.id.label("project_id"),
                Project.name.label("project_name"),
                Project.status.label("project_status"),
                Project.end_date.label("end_date"),
                User.full_name.label("manager_name"),
                func.coalesce(
                    task_counts.c.total_tasks, 0
                ).label("total_tasks"),
                func.coalesce(
                    task_counts.c.verified_tasks, 0
                ).label("verified_tasks"),
                func.coalesce(
                    task_counts.c.awaiting_verification_tasks, 0
                ).label("awaiting_verification_tasks"),
                func.coalesce(
                    task_counts.c.changes_requested_tasks, 0
                ).label("changes_requested_tasks"),
                func.coalesce(
                    task_counts.c.completed_tasks, 0
                ).label("completed_tasks"),
                func.coalesce(
                    task_counts.c.pending_tasks, 0
                ).label("pending_tasks"),
                func.coalesce(
                    task_counts.c.in_progress_tasks, 0
                ).label("in_progress_tasks"),
                func.coalesce(
                    task_counts.c.in_review_tasks, 0
                ).label("in_review_tasks"),
                func.coalesce(
                    task_counts.c.overdue_tasks, 0
                ).label("overdue_tasks"),
            )
            .select_from(Project)
            .outerjoin(User, User.id == Project.manager_id)
            .outerjoin(
                task_counts,
                task_counts.c.project_id == Project.id,
            )
            .order_by(Project.name, Project.id)
        )

        if current_user.role == "project_manager":
            statement = statement.where(
                Project.manager_id == current_user.id
            )

        for row in db.execute(statement).mappings().all():
            project = dict(row)

            project["completion_percentage"] = (
                round(
                    project["completed_tasks"] * 100
                    / project["total_tasks"],
                    2,
                )
                if project["total_tasks"]
                else 0
            )

            project["verification_percentage"] = (
                round(
                    project["verified_tasks"] * 100
                    / project["total_tasks"],
                    2,
                )
                if project["total_tasks"] else 0
            )

            project_progress.append(project)

    return {
        "project_progress": project_progress,
        "role": current_user.role,
        "user_name": current_user.full_name,
        "total_projects": total_projects,
        "total_tasks": total_tasks,
        "pending_tasks": pending,
        "in_progress_tasks": in_progress,
        "in_review_tasks": in_review,
        "completed_tasks": completed,
        "overdue_tasks": overdue,
        "completion_percentage": completion,
        "verified_tasks": verified_tasks,
        "awaiting_verification_tasks": awaiting_verification_tasks,
        "changes_requested_tasks": changes_requested_tasks,
        "verification_percentage": verification_percentage,
        "charts": {
            "task_status": [
                {"label": str(label), "value": count}
                for label, count in status_rows
            ],
            "task_priority": [
                {"label": str(label), "value": count}
                for label, count in priority_rows
            ],
        },
    }

router.include_router(employee_performance_router)

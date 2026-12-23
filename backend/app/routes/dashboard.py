
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Project, ProjectMember, Task, User
from app.routes.auth import get_current_user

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

    return {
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

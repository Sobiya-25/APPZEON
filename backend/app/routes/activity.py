from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import ActivityLog, Project, Task, User
from app.routes.auth import get_current_user

router = APIRouter(
    prefix="/api/activity",
    tags=["Activity History"],
)


@router.get("/")
def list_activity(
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(ActivityLog, User.full_name)
        .join(User, User.id == ActivityLog.user_id)
        .where(ActivityLog.entity_type == "task")
        .join(Task, Task.id == ActivityLog.entity_id)
    )

    if current_user.role == "project_manager":
        statement = statement.join(
            Project, Project.id == Task.project_id
        ).where(Project.manager_id == current_user.id)

    elif current_user.role == "developer":
        statement = statement.where(
            Task.assigned_to == current_user.id
        )

    rows = db.execute(
        statement
        .order_by(ActivityLog.created_at.desc())
        .limit(limit)
    ).all()

    return {
        "items": [
            {
                "id": activity.id,
                "user_id": activity.user_id,
                "user_name": name,
                "action": activity.action,
                "entity_type": activity.entity_type,
                "entity_id": activity.entity_id,
                "details": activity.details,
                "created_at": activity.created_at,
            }
            for activity, name in rows
        ],
        "total": len(rows),
    }

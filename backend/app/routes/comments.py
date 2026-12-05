from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Project, Task, TaskComment, User
from app.routes.auth import get_current_user
from app.services.activity import log_activity

router = APIRouter(
    prefix="/api/tasks",
    tags=["Task Comments"],
)


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


def accessible_task(task_id: str, db: Session, user: User):
    task = db.get(Task, task_id)

    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    project = db.get(Project, task.project_id)

    allowed = (
        user.role == "admin"
        or (
            user.role == "project_manager"
            and project is not None
            and project.manager_id == user.id
        )
        or (
            user.role == "developer"
            and task.assigned_to == user.id
        )
    )

    if not allowed:
        raise HTTPException(
            status_code=404,
            detail="Task not found or access denied.",
        )

    return task


@router.get("/{task_id}/comments")
def list_comments(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = accessible_task(task_id, db, current_user)

    rows = db.execute(
        select(TaskComment, User.full_name)
        .join(User, User.id == TaskComment.user_id)
        .where(TaskComment.task_id == task.id)
        .order_by(TaskComment.created_at.asc())
    ).all()

    return {
        "items": [
            {
                "id": comment.id,
                "task_id": comment.task_id,
                "user_id": comment.user_id,
                "user_name": name,
                "content": comment.content,
                "created_at": comment.created_at,
            }
            for comment, name in rows
        ],
        "total": len(rows),
    }


@router.post(
    "/{task_id}/comments",
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    task_id: str,
    data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = accessible_task(task_id, db, current_user)
    content = data.content.strip()

    if not content:
        raise HTTPException(
            status_code=422,
            detail="Comment cannot be empty.",
        )

    comment = TaskComment(
        task_id=task.id,
        user_id=current_user.id,
        content=content,
    )
    db.add(comment)

    log_activity(
        db,
        current_user.id,
        "comment_added",
        "task",
        task.id,
        f"Comment added by {current_user.full_name}",
    )

    db.commit()
    db.refresh(comment)

    return {
        "id": comment.id,
        "task_id": comment.task_id,
        "user_id": comment.user_id,
        "user_name": current_user.full_name,
        "content": comment.content,
        "created_at": comment.created_at,
    }

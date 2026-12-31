from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import PersonalTodo, User
from app.routes.auth import get_current_user

from app.schemas.personal_todo import (
    PersonalTodoCreate,
    PersonalTodoResponse,
    PersonalTodoUpdate,
    TodoPriority,
    TodoStatus,
)


router = APIRouter(
    prefix="/api/personal-todos",
    tags=["Private Personal To-Do List"],
)


class PersonalTodoListResponse(BaseModel):
    items: list[PersonalTodoResponse]
    total: int
    pending: int
    completed: int
    matching: int


def require_private_access(user: User):
    if not user.is_active or user.role not in {
        "admin",
        "project_manager",
        "developer",
        "hr",
    }:
        raise HTTPException(
            status_code=403,
            detail="Access denied.",
        )


def private_response(response: Response):
    response.headers["Cache-Control"] = "no-store"


def get_owned_todo(
    db: Session,
    todo_id: str,
    user: User,
    for_update: bool = False,
):
    require_private_access(user)

    query = select(PersonalTodo).where(
        PersonalTodo.id == todo_id,
        PersonalTodo.owner_id == user.id,
    )

    if for_update:
        query = query.with_for_update()

    todo = db.scalar(query)

    if todo is None:
        raise HTTPException(
            status_code=404,
            detail="To-do item not found.",
        )

    return todo


@router.post(
    "/",
    response_model=PersonalTodoResponse,
    status_code=201,
)
def create_personal_todo(
    data: PersonalTodoCreate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_private_access(current_user)
    private_response(response)

    todo = PersonalTodo(
        owner_id=current_user.id,
        title=data.title,
        notes=data.notes,
        priority=data.priority,
        due_date=data.due_date,
        status="pending",
        version=1,
    )

    db.add(todo)
    db.commit()
    db.refresh(todo)

    return todo


@router.get(
    "/",
    response_model=PersonalTodoListResponse,
)
def list_personal_todos(
    response: Response,
    todo_status: TodoStatus | None = Query(
        default=None,
        alias="status",
    ),
    priority: TodoPriority | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_private_access(current_user)
    private_response(response)

    owner_filter = PersonalTodo.owner_id == current_user.id

    counts = dict(
        db.execute(
            select(
                PersonalTodo.status,
                func.count(PersonalTodo.id),
            )
            .where(owner_filter)
            .group_by(PersonalTodo.status)
        ).all()
    )

    pending = counts.get("pending", 0)
    completed = counts.get("completed", 0)

    filters = [owner_filter]

    if todo_status is not None:
        filters.append(PersonalTodo.status == todo_status)

    if priority is not None:
        filters.append(PersonalTodo.priority == priority)

    matching = db.scalar(
        select(func.count(PersonalTodo.id))
        .where(*filters)
    ) or 0

    items = db.scalars(
        select(PersonalTodo)
        .where(*filters)
        .order_by(
            case(
                (PersonalTodo.status == "pending", 0),
                else_=1,
            ),
            PersonalTodo.due_date.asc().nullslast(),
            PersonalTodo.created_at.desc(),
            PersonalTodo.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    return PersonalTodoListResponse(
        items=[
            PersonalTodoResponse.model_validate(item)
            for item in items
        ],
        total=pending + completed,
        pending=pending,
        completed=completed,
        matching=matching,
    )


@router.get(
    "/{todo_id}",
    response_model=PersonalTodoResponse,
)
def get_personal_todo(
    todo_id: str,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    private_response(response)

    return get_owned_todo(
        db,
        todo_id,
        current_user,
    )


@router.patch(
    "/{todo_id}",
    response_model=PersonalTodoResponse,
)
def update_personal_todo(
    todo_id: str,
    data: PersonalTodoUpdate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    private_response(response)

    todo = get_owned_todo(
        db,
        todo_id,
        current_user,
        for_update=True,
    )

    if data.version != todo.version:
        raise HTTPException(
            status_code=409,
            detail="To-do item changed. Refresh and retry.",
        )

    fields = data.model_fields_set - {"version"}
    now = datetime.now(timezone.utc)

    for field in ("title", "notes", "priority", "due_date"):
        if field in fields:
            value = getattr(data, field)

            if field == "notes" and value is None:
                value = ""

            setattr(todo, field, value)

    if "status" in fields and data.status != todo.status:
        todo.status = data.status

        todo.completed_at = (
            now if data.status == "completed" else None
        )

    todo.version += 1
    todo.updated_at = now

    db.commit()
    db.refresh(todo)

    return todo


@router.delete(
    "/{todo_id}",
    status_code=204,
)
def delete_personal_todo(
    todo_id: str,
    version: int = Query(ge=1, le=2147483647),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    todo = get_owned_todo(
        db,
        todo_id,
        current_user,
        for_update=True,
    )

    if version != todo.version:
        raise HTTPException(
            status_code=409,
            detail="To-do item changed. Refresh and retry.",
        )

    db.delete(todo)
    db.commit()

    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"},
    )

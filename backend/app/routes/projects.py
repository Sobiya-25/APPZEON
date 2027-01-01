
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.database import get_db
from app.models.entities import (
    ActivityLog,
    Project,
    ProjectMember,
    User,
)
from app.routes.auth import get_current_user
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/projects",
    tags=["Project Management"],
)


# ---------------------------------------------------------
# VALIDATION HELPERS
# ---------------------------------------------------------

def validate_project_dates(start_date, end_date):
    if start_date and end_date and end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Project end date cannot be earlier than its start date.",
        )


def validate_manager(db: Session, manager_id: str):
    manager = db.get(User, manager_id)

    if manager is None or not manager.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Project Manager does not exist or is inactive.",
        )

    if manager.role != "project_manager":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected user is not a Project Manager.",
        )

    return manager


# ---------------------------------------------------------
# PROJECT RESPONSE
# ---------------------------------------------------------

def project_to_response(
    db: Session,
    project: Project,
) -> ProjectResponse:

    developer_ids = db.scalars(
        select(ProjectMember.developer_id)
        .where(ProjectMember.project_id == project.id)
        .order_by(ProjectMember.added_at.asc())
    ).all()

    manager = db.get(User, project.manager_id)
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description or "",
        status=project.status,
        start_date=project.start_date,
        end_date=project.end_date,
        manager_id=project.manager_id,
        manager_name=manager.full_name if manager else None,
        developer_ids=list(developer_ids),
        created_by=project.created_by,
        created_at=project.created_at,
    )


# ---------------------------------------------------------
# PROJECT VISIBILITY
#
# Admin: all projects
# Project Manager: assigned projects
# Developer: projects where they are members
# ---------------------------------------------------------

def get_visible_project(
    db: Session,
    project_id: str,
    user: User,
) -> Project:

    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    if user.role == "admin":
        return project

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
# LIST PROJECTS
# ---------------------------------------------------------

@router.get(
    "/",
    response_model=list[ProjectResponse],
)
def list_projects(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    project_status: str | None = Query(
        default=None,
        alias="status",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    query = select(Project)

    if current_user.role == "project_manager":
        query = query.where(
            Project.manager_id == current_user.id
        )

    elif current_user.role == "developer":
        query = (
            query.join(
                ProjectMember,
                ProjectMember.project_id == Project.id,
            )
            .where(
                ProjectMember.developer_id == current_user.id
            )
        )

    elif current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view projects.",
        )

    if search and search.strip():
        query = query.where(
            Project.name.ilike(f"%{search.strip()}%")
        )

    if project_status:
        allowed_statuses = {
            "planned",
            "active",
            "on_hold",
            "completed",
        }

        if project_status not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid project status filter.",
            )

        query = query.where(
            Project.status == project_status
        )

    query = (
        query.distinct()
        .order_by(Project.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    projects = db.scalars(query).all()

    return [
        project_to_response(db, project)
        for project in projects
    ]


# ---------------------------------------------------------
# CREATE PROJECT
# ADMIN ONLY
# ---------------------------------------------------------

@router.post(
    "/",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    data: ProjectCreateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):

    try:
        validate_project_dates(
            data.start_date,
            data.end_date,
        )

        manager_id = data.manager_id

        if not manager_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Please assign a Project Manager.",
            )

        validate_manager(
            db,
            manager_id,
        )

        project = Project(
            name=data.name,
            description=data.description,
            status=data.status,
            start_date=data.start_date,
            end_date=data.end_date,
            manager_id=manager_id,
            created_by=current_admin.id,
        )

        db.add(project)
        db.flush()

        # Admin assigns the Project Manager.
        # Project Managers assign Developers to tasks.
        # Existing project memberships are not modified.

        db.add(
            ActivityLog(
                user_id=current_admin.id,
                action="project_created",
                entity_type="project",
                entity_id=project.id,
                details=f"Created project: {project.name}",
            )
        )

        db.commit()
        db.refresh(project)

        return project_to_response(
            db,
            project,
        )

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while creating project"
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating project.",
        ) from exc


# ---------------------------------------------------------
# GET PROJECT DEVELOPERS
#
# Admin: can view developers.
# Assigned Project Manager: can view developers.
# Developer: cannot access this endpoint.
# ---------------------------------------------------------

@router.get("/{project_id}/developers")
def get_project_developers(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    if current_user.role not in {
        "admin",
        "project_manager",
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins and Project Managers can view Developers.",
        )

    project = get_visible_project(
        db,
        project_id,
        current_user,
    )

    developers = db.scalars(
        select(User)
        .where(
            User.role == "developer",
            User.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
    ).all()

    existing_member_ids = set(
        db.scalars(
            select(ProjectMember.developer_id).where(
                ProjectMember.project_id == project.id
            )
        ).all()
    )

    return [
        {
            "id": developer.id,
            "full_name": developer.full_name,
            "email": developer.email,
            "is_project_member": (
                developer.id in existing_member_ids
            ),
        }
        for developer in developers
    ]


# ---------------------------------------------------------
# GET SINGLE PROJECT
# ---------------------------------------------------------

@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
)
def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    project = get_visible_project(
        db,
        project_id,
        current_user,
    )

    return project_to_response(
        db,
        project,
    )


# ---------------------------------------------------------
# UPDATE PROJECT
# ADMIN ONLY
# ---------------------------------------------------------

@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
)
def update_project(
    project_id: str,
    data: ProjectUpdateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):

    try:
        project = db.get(
            Project,
            project_id,
        )

        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        fields = data.model_fields_set

        if not fields:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide at least one field to update.",
            )

        if "name" in fields:
            if data.name is None or not data.name.strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Project name cannot be empty.",
                )

        if "status" in fields and data.status is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Project status cannot be empty.",
            )

        if "manager_id" in fields:
            if not data.manager_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Project Manager cannot be empty.",
                )

            validate_manager(
                db,
                data.manager_id,
            )

        new_start = (
            data.start_date
            if "start_date" in fields
            else project.start_date
        )

        new_end = (
            data.end_date
            if "end_date" in fields
            else project.end_date
        )

        validate_project_dates(
            new_start,
            new_end,
        )

        # Only these project fields are editable.
        # developer_ids is deliberately not processed.

        allowed_fields = (
            "name",
            "description",
            "status",
            "start_date",
            "end_date",
            "manager_id",
        )

        for field in allowed_fields:
            if field in fields:
                value = getattr(data, field)

                if field == "description" and value is None:
                    value = ""

                setattr(
                    project,
                    field,
                    value,
                )

        db.add(
            ActivityLog(
                user_id=current_admin.id,
                action="project_updated",
                entity_type="project",
                entity_id=project.id,
                details="Project details or Project Manager updated.",
            )
        )

        db.flush()
        db.refresh(project)

        response = project_to_response(
            db,
            project,
        )

        db.commit()

        return response

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while updating project %s",
            project_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating project. Check backend logs.",
        ) from exc

    except Exception as exc:
        db.rollback()

        logger.exception(
            "Unexpected error while updating project %s",
            project_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected error while updating project. Check backend logs.",
        ) from exc


# ---------------------------------------------------------
# DELETE PROJECT
# ADMIN ONLY
# ---------------------------------------------------------

@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):

    try:
        project = db.get(
            Project,
            project_id,
        )

        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        db.add(
            ActivityLog(
                user_id=current_admin.id,
                action="project_deleted",
                entity_type="project",
                entity_id=project.id,
                details=f"Deleted project: {project.name}",
            )
        )

        db.delete(project)
        db.commit()

        return None

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception(
            "Database error while deleting project %s",
            project_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting project.",
        ) from exc

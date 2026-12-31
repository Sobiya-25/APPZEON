from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.database import get_db

from app.models.entities import (
    Client,
    ClientProjectLink,
    Project,
    User,
)

from app.schemas.client import (
    ClientFields,
    ClientCreate,
    ClientUpdate,
    ClientResponse,
    ClientListResponse,
    ClientProjectResponse,
    ClientStatus,
)

router = APIRouter(
    prefix="/api/clients",
    tags=["Client Management"],
    dependencies=[Depends(require_admin)],
)

def save_changes(db):
    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Client record conflicts with existing data.",
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save client changes.",
        ) from exc

def validate_manager(db, manager_id):
    if manager_id is None:
        return

    manager = db.get(User, manager_id)

    if (
        manager is None
        or manager.role != "project_manager"
        or not manager.is_active
    ):
        raise HTTPException(
            status_code=400,
            detail="Select an active Project Manager.",
        )

def get_client(db, client_id, for_update=False):
    statement = select(Client).where(
        Client.id == client_id
    )

    if for_update:
        statement = statement.with_for_update()

    client = db.scalar(statement)

    if client is None:
        raise HTTPException(
            status_code=404,
            detail="Client not found.",
        )

    return client

def client_query():
    project_count = (
        select(func.count(ClientProjectLink.project_id))
        .where(ClientProjectLink.client_id == Client.id)
        .correlate(Client)
        .scalar_subquery()
    )

    return (
        select(
            Client,
            User.full_name,
            project_count,
        )
        .select_from(Client)
        .outerjoin(
            User,
            User.id == Client.assigned_manager_id,
        )
    )

def serialize_client(client, manager_name, project_count):
    result = {
        field: getattr(client, field)
        for field in ClientFields.model_fields
    }

    result.update({
        "id": client.id,
        "client_code": f"TSK-CLT-{client.id:05d}",
        "assigned_manager_name": manager_name,
        "project_count": project_count or 0,
        "created_by": client.created_by,
        "version": client.version,
        "created_at": client.created_at,
        "updated_at": client.updated_at,
    })

    return result

def read_client(db, client_id):
    row = db.execute(
        client_query().where(Client.id == client_id)
    ).first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Client not found.",
        )

    return serialize_client(*row)

# CREATE CLIENT

@router.post(
    "/",
    response_model=ClientResponse,
    status_code=201,
)
def create_client(
    data: ClientCreate,
    response: Response,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    validate_manager(
        db,
        data.assigned_manager_id,
    )

    client = Client(
        **data.model_dump(),
        created_by=current_admin.id,
    )

    db.add(client)
    save_changes(db)
    db.refresh(client)

    response.headers["Cache-Control"] = "no-store"

    return read_client(db, client.id)

# LIST AND SEARCH CLIENTS

@router.get(
    "/",
    response_model=ClientListResponse,
)
def list_clients(
    response: Response,
    search: str | None = Query(default=None, max_length=200),
    status: ClientStatus | None = None,
    manager_id: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    conditions = []

    if status:
        conditions.append(Client.status == status)

    if manager_id:
        conditions.append(
            Client.assigned_manager_id == manager_id
        )

    if search and search.strip():
        value = search.strip().lower()

        matches = [
            func.lower(column).contains(
                value,
                autoescape=True,
            )
            for column in (
                Client.name,
                Client.company,
                Client.email,
                Client.phone,
                Client.industry,
            )
        ]

        if value.startswith("tsk-clt-"):
            number = value.removeprefix("tsk-clt-")

            if (
                number.isascii()
                and number.isdigit()
                and len(number) <= 10
                and int(number) <= 2147483647
            ):
                matches.append(Client.id == int(number))

        conditions.append(or_(*matches))

    total = db.scalar(
        select(func.count(Client.id))
        .where(*conditions)
    ) or 0

    rows = db.execute(
        client_query()
        .where(*conditions)
        .order_by(Client.created_at.desc(), Client.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()

    response.headers["Cache-Control"] = "no-store"

    return {
        "items": [
            serialize_client(*row)
            for row in rows
        ],
        "total": total,
        "skip": skip,
        "limit": limit,
    }

# CLIENT DETAILS

@router.get(
    "/{client_id}",
    response_model=ClientResponse,
)
def client_details(
    client_id: int,
    response: Response,
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"

    return read_client(db, client_id)

# UPDATE CLIENT

@router.patch(
    "/{client_id}",
    response_model=ClientResponse,
)
def update_client(
    client_id: int,
    data: ClientUpdate,
    response: Response,
    db: Session = Depends(get_db),
):
    client = get_client(
        db,
        client_id,
        for_update=True,
    )

    if client.version != data.version:
        raise HTTPException(
            status_code=409,
            detail="Client details changed. Refresh and retry.",
        )

    changes = data.model_dump(
        exclude_unset=True,
        exclude={"version"},
    )

    for field in ("name", "status"):
        if field in changes and changes[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be empty.",
            )

    if "assigned_manager_id" in changes:
        validate_manager(
            db,
            changes["assigned_manager_id"],
        )

    if changes:
        for key, value in changes.items():
            setattr(client, key, value)

        client.version += 1
        client.updated_at = datetime.now(timezone.utc)

        save_changes(db)

    response.headers["Cache-Control"] = "no-store"

    return read_client(db, client_id)

# VIEW LINKED PROJECTS

@router.get(
    "/{client_id}/projects",
    response_model=list[ClientProjectResponse],
)
def list_client_projects(
    client_id: int,
    response: Response,
    db: Session = Depends(get_db),
):
    get_client(db, client_id)

    projects = db.execute(
        select(Project.id, Project.name)
        .join(
            ClientProjectLink,
            ClientProjectLink.project_id == Project.id,
        )
        .where(ClientProjectLink.client_id == client_id)
        .order_by(Project.name, Project.id)
    ).all()

    response.headers["Cache-Control"] = "no-store"

    return [
        {
            "project_id": project_id,
            "project_name": project_name,
        }
        for project_id, project_name in projects
    ]

# LINK PROJECT TO CLIENT

@router.put(
    "/{client_id}/projects/{project_id}",
    response_model=ClientProjectResponse,
)
def link_client_project(
    client_id: int,
    project_id: str,
    response: Response,
    db: Session = Depends(get_db),
):
    get_client(
        db,
        client_id,
        for_update=True,
    )

    project = db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .with_for_update()
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found.",
        )

    link = db.get(
        ClientProjectLink,
        project_id,
    )

    if link is not None:
        if link.client_id != client_id:
            raise HTTPException(
                status_code=409,
                detail="Project is linked to another client.",
            )

    else:
        db.add(
            ClientProjectLink(
                project_id=project_id,
                client_id=client_id,
            )
        )

    result = {
        "project_id": project.id,
        "project_name": project.name,
    }

    save_changes(db)

    response.headers["Cache-Control"] = "no-store"

    return result

# UNLINK PROJECT FROM CLIENT

@router.delete(
    "/{client_id}/projects/{project_id}",
    status_code=204,
)
def unlink_client_project(
    client_id: int,
    project_id: str,
    db: Session = Depends(get_db),
):
    get_client(
        db,
        client_id,
        for_update=True,
    )

    link = db.get(
        ClientProjectLink,
        project_id,
    )

    if link is not None:
        if link.client_id != client_id:
            raise HTTPException(
                status_code=404,
                detail="Client project link not found.",
            )

        requests = db.scalars(
            select(ClientRequirement)
            .where(
                ClientRequirement.client_id == client_id,
                ClientRequirement.project_id == project_id,
            )
            .with_for_update()
        ).all()

        for request in requests:
            request.project_id = None
            request.version += 1
            request.updated_at = datetime.now(timezone.utc)

        db.flush()
        db.delete(link)
        save_changes(db)

    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"},
    )



# CLIENT PROJECT REQUIREMENTS

from app.models.entities import ClientRequirement

from app.schemas.client_requirement import (
    ClientRequirementFields,
    ClientRequirementCreate,
    ClientRequirementUpdate,
    ClientRequirementResponse,
    ClientRequirementList,
)

def validate_requirement_project(db, client_id, values):
    project_id = values.get("project_id")

    if project_id is None:
        return

    if (
        values["requirement_status"] != "finalized"
        or values["proposal_status"] != "approved"
    ):
        raise HTTPException(
            status_code=422,
            detail="Finalize requirements and approve the proposal first.",
        )

    link = db.scalar(
        select(ClientProjectLink)
        .where(ClientProjectLink.project_id == project_id)
        .with_for_update()
    )

    if link is None or link.client_id != client_id:
        raise HTTPException(
            status_code=409,
            detail="Link this project to the selected client first.",
        )

def requirement_query():
    return select(
        ClientRequirement,
        Project.name,
    ).outerjoin(
        Project,
        Project.id == ClientRequirement.project_id,
    )

def serialize_requirement(item, project_name):
    result = {
        field: getattr(item, field)
        for field in ClientRequirementFields.model_fields
    }

    result.update({
        "id": item.id,
        "client_id": item.client_id,
        "request_code": f"TSK-REQ-{item.id:05d}",
        "project_name": project_name,
        "created_by": item.created_by,
        "version": item.version,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    })

    return result

def read_requirement(db, client_id, requirement_id):
    row = db.execute(
        requirement_query().where(
            ClientRequirement.client_id == client_id,
            ClientRequirement.id == requirement_id,
        )
    ).first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Project request not found.",
        )

    return serialize_requirement(*row)

@router.post(
    "/{client_id}/requirements",
    response_model=ClientRequirementResponse,
    status_code=201,
)
def create_client_requirement(
    client_id: int,
    data: ClientRequirementCreate,
    response: Response,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    client = get_client(
        db, client_id, for_update=True
    )

    if client.status == "inactive":
        raise HTTPException(
            status_code=409,
            detail="Reactivate the client before creating a request.",
        )

    values = data.model_dump()

    validate_requirement_project(
        db, client_id, values
    )

    item = ClientRequirement(
        client_id=client_id,
        created_by=current_admin.id,
        **values,
    )

    db.add(item)
    save_changes(db)
    db.refresh(item)

    response.headers["Cache-Control"] = "no-store"

    return read_requirement(db, client_id, item.id)

@router.get(
    "/{client_id}/requirements",
    response_model=ClientRequirementList,
)
def list_client_requirements(
    client_id: int,
    response: Response,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    get_client(db, client_id)

    condition = ClientRequirement.client_id == client_id

    total = db.scalar(
        select(func.count(ClientRequirement.id))
        .where(condition)
    ) or 0

    rows = db.execute(
        requirement_query()
        .where(condition)
        .order_by(
            ClientRequirement.created_at.desc(),
            ClientRequirement.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    response.headers["Cache-Control"] = "no-store"

    return {
        "items": [
            serialize_requirement(*row)
            for row in rows
        ],
        "total": total,
        "skip": skip,
        "limit": limit,
    }

@router.get(
    "/{client_id}/requirements/{requirement_id}",
    response_model=ClientRequirementResponse,
)
def get_client_requirement(
    client_id: int,
    requirement_id: int,
    response: Response,
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"

    return read_requirement(
        db, client_id, requirement_id
    )

@router.patch(
    "/{client_id}/requirements/{requirement_id}",
    response_model=ClientRequirementResponse,
)
def update_client_requirement(
    client_id: int,
    requirement_id: int,
    data: ClientRequirementUpdate,
    response: Response,
    db: Session = Depends(get_db),
):
    get_client(db, client_id, for_update=True)

    item = db.scalar(
        select(ClientRequirement)
        .where(
            ClientRequirement.id == requirement_id,
            ClientRequirement.client_id == client_id,
        )
        .with_for_update()
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Project request not found.",
        )

    if item.version != data.version:
        raise HTTPException(
            status_code=409,
            detail="Project request changed. Refresh and retry.",
        )

    supplied = data.model_dump(
        exclude_unset=True,
        exclude={"version"},
    )

    for field in (
        "title",
        "service_type",
        "budget_currency",
        "requirement_status",
        "proposal_status",
    ):
        if field in supplied and supplied[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be empty.",
            )

    values = {
        field: getattr(item, field)
        for field in ClientRequirementFields.model_fields
    }

    values.update(supplied)

    validate_requirement_project(
        db, client_id, values
    )

    changes = {
        key: value
        for key, value in supplied.items()
        if getattr(item, key) != value
    }

    if changes:
        for key, value in changes.items():
            setattr(item, key, value)

        item.version += 1
        item.updated_at = datetime.now(timezone.utc)

        save_changes(db)

    response.headers["Cache-Control"] = "no-store"

    return read_requirement(
        db, client_id, requirement_id
    )

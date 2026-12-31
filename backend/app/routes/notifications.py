from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.permissions import require_admin_or_manager
from app.routes.auth import get_current_user
from app.models.entities import (
    Notification,
    Project,
    ProjectMember,
    User,
    utc_now,
)
from app.schemas.notification import (
    NotificationCreate,
    NotificationResponse,
    NotificationListResponse,
    NotificationSendResponse,
    NotificationReadResponse,
    NotificationRecipientResponse,
)


router = APIRouter(
    prefix="/api/notifications",
    tags=["Notifications"],
)


# Determine which employees the current user can notify.

def eligible_recipients(
    db: Session,
    current_user: User,
    project_id: UUID | None,
):
    query = select(User).where(
        User.is_active.is_(True),
        User.id != current_user.id,
    )

    if current_user.role == "project_manager":
        if project_id is None:
            raise HTTPException(
                status_code=400,
                detail="Select a project.",
            )

        project = db.scalar(
            select(Project).where(
                Project.id == str(project_id),
                Project.manager_id == current_user.id,
            )
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

        return query.where(
            User.role == "developer",
            User.id.in_(
                select(ProjectMember.developer_id).where(
                    ProjectMember.project_id == project.id
                )
            ),
        )

    # Admin can notify active managers and developers.

    query = query.where(
        User.role.in_(["project_manager", "developer", "hr"] if project_id is None else ["project_manager", "developer"])
    )

    if project_id is not None:
        project = db.get(Project, str(project_id))

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

        query = query.where(
            or_(
                User.id == project.manager_id,
                User.id.in_(
                    select(ProjectMember.developer_id).where(
                        ProjectMember.project_id == project.id
                    )
                ),
            )
        )

    return query


# Get available notification recipients.

@router.get(
    "/recipients",
    response_model=list[NotificationRecipientResponse],
)
def get_recipients(
    project_id: UUID | None = None,
    current_user: User = Depends(require_admin_or_manager),
    db: Session = Depends(get_db),
):
    query = eligible_recipients(
        db,
        current_user,
        project_id,
    )

    return db.scalars(
        query.order_by(User.full_name)
    ).all()


# Send a notification.

@router.post(
    "/send",
    response_model=NotificationSendResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_notification(
    data: NotificationCreate,
    current_user: User = Depends(require_admin_or_manager),
    db: Session = Depends(get_db),
):
    if (
        current_user.role != "admin"
        and data.send_to_all
    ):
        raise HTTPException(
            status_code=403,
            detail="Only administrators can broadcast notifications.",
        )

    query = eligible_recipients(
        db,
        current_user,
        data.project_id,
    )

    recipient_ids = {
        str(user_id) for user_id in data.recipient_ids
    }

    if not data.send_to_all:
        query = query.where(
            User.id.in_(recipient_ids)
        )

    recipients = db.scalars(query).all()

    if not data.send_to_all:
        allowed_ids = {
            user.id for user in recipients
        }

        if allowed_ids != recipient_ids:
            raise HTTPException(
                status_code=403,
                detail="One or more recipients are not permitted.",
            )

    if not recipients:
        raise HTTPException(
            status_code=400,
            detail="No eligible recipients found.",
        )

    notification_type = (
        "announcement"
        if current_user.role == "admin"
        else "instruction"
    )

    notifications = [
        Notification(
            recipient_id=recipient.id,
            sender_id=current_user.id,
            project_id=(
                str(data.project_id)
                if data.project_id
                else None
            ),
            notification_type=notification_type,
            title=data.title,
            message=data.message,
        )
        for recipient in recipients
    ]

    db.add_all(notifications)
    db.commit()

    return NotificationSendResponse(
        message="Notifications sent successfully.",
        sent_count=len(notifications),
    )


# Get notifications belonging to the logged-in user.

@router.get(
    "",
    response_model=NotificationListResponse,
)
def get_notifications(
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        select(Notification, User.full_name)
        .outerjoin(
            User,
            Notification.sender_id == User.id,
        )
        .where(
            Notification.recipient_id == current_user.id
        )
    )

    if unread_only:
        query = query.where(
            Notification.read_at.is_(None)
        )

    rows = db.execute(
        query.order_by(
            Notification.created_at.desc(),
            Notification.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    items = [
        NotificationResponse.model_validate(
            notification
        ).model_copy(
            update={"sender_name": sender_name}
        )
        for notification, sender_name in rows
    ]

    unread_count = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.recipient_id == current_user.id,
            Notification.read_at.is_(None),
        )
    )

    return NotificationListResponse(
        items=items,
        unread_count=unread_count or 0,
    )


# Mark all personal notifications as read.

@router.patch(
    "/read-all",
    response_model=NotificationReadResponse,
)
def mark_all_as_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = db.execute(
        update(Notification)
        .where(
            Notification.recipient_id == current_user.id,
            Notification.read_at.is_(None),
        )
        .values(read_at=utc_now())
    )

    db.commit()

    return NotificationReadResponse(
        message="All notifications marked as read.",
        updated_count=result.rowcount,
    )


# Mark one personal notification as read.

@router.patch(
    "/{notification_id}/read",
    response_model=NotificationReadResponse,
)
def mark_as_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notification = db.scalar(
        select(Notification)
        .where(
            Notification.id == str(notification_id),
            Notification.recipient_id == current_user.id,
        )
        .with_for_update()
    )

    if notification is None:
        raise HTTPException(
            status_code=404,
            detail="Notification not found.",
        )

    updated_count = 0

    if notification.read_at is None:
        notification.read_at = utc_now()
        updated_count = 1

    db.commit()

    return NotificationReadResponse(
        message="Notification marked as read.",
        updated_count=updated_count,
    )
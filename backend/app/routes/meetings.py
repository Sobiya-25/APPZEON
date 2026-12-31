from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.permissions import require_roles
from app.models.business_operations import interviews

from app.models.entities import (
    BusinessMeeting,
    MeetingParticipant,
    Client,
    ClientProjectLink,
    Project,
    ProjectMember,
    LeaveRequest,
    Notification,
    User,
)

from app.schemas.meeting import (
    MeetingCreate,
    MeetingUpdate,
    MeetingResponse,
    MeetingListResponse,
    MeetingStatusUpdate,
    MeetingRSVPUpdate,
    MeetingStatus,
)


router = APIRouter(
    prefix="/api/meetings",
    tags=["Meeting Scheduler"],
)

require_meeting_user = require_roles(
    "admin",
    "project_manager",
    "developer",
    "hr",
)

require_meeting_organizer = require_roles("admin", "project_manager", "hr")

IST = timezone(timedelta(hours=5, minutes=30))

ACTIVE_ROLES = (
    "admin",
    "project_manager",
    "developer",
    "hr",
)


# Serialize scheduling mutations in PostgreSQL.

def lock_scheduler(db):
    db.execute(
        text("SELECT pg_advisory_xact_lock(94281423)")
    )


def save_changes(db):
    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Meeting changes conflict with existing records.",
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save meeting changes.",
        ) from exc


def utc_now():
    return datetime.now(timezone.utc)


def no_store(response):
    response.headers["Cache-Control"] = "no-store"


# ROLE-BASED ACCESS

def can_manage(meeting, user):
    return (
        user.role == "admin"
        or (
            user.role in ("project_manager", "hr")
            and meeting.organizer_id == user.id
        )
    )


def get_meeting(db, meeting_id, user, for_update=False):
    statement = select(BusinessMeeting).where(
        BusinessMeeting.id == str(meeting_id)
    )

    if for_update:
        statement = statement.with_for_update()

    meeting = db.scalar(statement)

    if meeting is None:
        raise HTTPException(
            status_code=404,
            detail="Meeting not found.",
        )

    if user.role != "admin":
        participant = db.get(
            MeetingParticipant,
            (meeting.id, user.id),
        )

        if participant is None:
            raise HTTPException(
                status_code=404,
                detail="Meeting not found.",
            )

    return meeting


def ensure_editable(meeting, user, version):
    if not can_manage(meeting, user):
        raise HTTPException(
            status_code=403,
            detail="You cannot manage this meeting.",
        )

    if meeting.version != version:
        raise HTTPException(
            status_code=409,
            detail="Meeting changed. Refresh and retry.",
        )

    if meeting.status != "scheduled":
        raise HTTPException(
            status_code=409,
            detail="Only scheduled meetings can be changed.",
        )


# VALIDATE PROJECT AND CLIENT ACCESS

def resolve_scope(db, user, client_id, project_id):
    client = None
    project = None

    if client_id is not None:
        client = db.get(Client, client_id)

        if (
            client is None
            or (
                user.role == "project_manager"
                and client.assigned_manager_id != user.id
            )
        ):
            raise HTTPException(
                status_code=404,
                detail="Client not found.",
            )

        if client.status == "inactive":
            raise HTTPException(
                status_code=409,
                detail="Cannot schedule a meeting for an inactive client.",
            )

    if project_id is not None:
        project = db.get(Project, str(project_id))

        if (
            project is None
            or (
                user.role == "project_manager"
                and project.manager_id != user.id
            )
        ):
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

    if client is not None and project is not None:
        link = db.get(ClientProjectLink, project.id)

        if link is None or link.client_id != client.id:
            raise HTTPException(
                status_code=422,
                detail="The selected project is not linked to this client.",
            )

    return client, project


def eligible_users(db, user, project=None):
    statement = select(User).where(
        User.is_active.is_(True),
        User.role.in_(ACTIVE_ROLES),
    )

    if user.role == "project_manager":
        allowed = [
            User.role == "admin",
            User.id == user.id,
        ]

        if project is not None:
            allowed.append(
                and_(
                    User.role == "developer",
                    User.id.in_(
                        select(ProjectMember.developer_id)
                        .where(
                            ProjectMember.project_id == project.id
                        )
                    ),
                )
            )

        statement = statement.where(or_(*allowed))

    return db.scalars(
        statement.order_by(User.full_name, User.id)
    ).all()


def assigned_client_manager(db, client):
    if client is None or client.assigned_manager_id is None:
        return None

    manager = db.get(User, client.assigned_manager_id)

    if (
        manager is not None
        and manager.is_active
        and manager.role == "project_manager"
    ):
        return manager.id

    return None


def resolve_participants(db, user, organizer_id, data):
    if user.role == "hr" and (
        data.meeting_type != "internal"
        or data.client_id is not None
        or data.project_id is not None
    ):
        raise HTTPException(status_code=403,
                            detail="HR can schedule internal employee meetings only.")

    client, project = resolve_scope(
        db,
        user,
        data.client_id,
        data.project_id,
    )

    if (
        user.role == "project_manager"
        and data.meeting_type == "company_wide"
    ):
        raise HTTPException(
            status_code=403,
            detail="Only Admin can schedule company-wide meetings.",
        )

    if (
        user.role == "project_manager"
        and data.meeting_type == "internal"
        and project is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Select your project for an internal team meeting.",
        )

    eligible = eligible_users(db, user, project)
    eligible_ids = {person.id for person in eligible}

    requested = {
        str(user_id)
        for user_id in data.participant_ids
    }

    if not requested.issubset(eligible_ids):
        raise HTTPException(
            status_code=403,
            detail="One or more participants are inactive or outside your permitted team.",
        )

    if data.meeting_type == "company_wide":
        requested = set(eligible_ids)

    requested.add(organizer_id)

    if data.meeting_type == "client_meeting":
        manager_id = assigned_client_manager(
            db, client
        )

        if manager_id is not None:
            requested.add(manager_id)

    if not requested.issubset(eligible_ids):
        raise HTTPException(
            status_code=409,
            detail="A required organizer or project manager is not eligible.",
        )

    if (
        len(requested) < 2
        and data.meeting_type != "client_meeting"
    ):
        raise HTTPException(
            status_code=422,
            detail="Invite at least one additional employee.",
        )

    return requested


# AVAILABILITY CHECKS

def check_availability(
    db,
    participant_ids,
    starts_at,
    ends_at,
    exclude_meeting_id=None,
):
    overlap = (
        select(MeetingParticipant.user_id)
        .join(
            BusinessMeeting,
            BusinessMeeting.id == MeetingParticipant.meeting_id,
        )
        .where(
            MeetingParticipant.user_id.in_(participant_ids),
            MeetingParticipant.rsvp_status != "declined",
            BusinessMeeting.status == "scheduled",
            BusinessMeeting.starts_at < ends_at,
            BusinessMeeting.ends_at > starts_at,
        )
    )

    if exclude_meeting_id is not None:
        overlap = overlap.where(
            BusinessMeeting.id != exclude_meeting_id
        )

    busy_ids = set(db.scalars(overlap).all())
    busy_ids.update(db.scalars(select(interviews.c.interviewer_id).where(
        interviews.c.interviewer_id.in_(participant_ids),
        interviews.c.status == "scheduled",
        interviews.c.starts_at < ends_at,
        interviews.c.ends_at > starts_at,
    )).all())

    first_day = starts_at.astimezone(IST).date()

    last_day = (
        ends_at - timedelta(microseconds=1)
    ).astimezone(IST).date()

    leave_ids = set(
        db.scalars(
            select(LeaveRequest.user_id)
            .where(
                LeaveRequest.user_id.in_(participant_ids),
                LeaveRequest.status == "approved",
                LeaveRequest.start_date <= last_day,
                LeaveRequest.end_date >= first_day,
            )
        ).all()
    )

    unavailable_ids = busy_ids | leave_ids

    if unavailable_ids:
        names = db.scalars(
            select(User.full_name)
            .where(User.id.in_(unavailable_ids))
            .order_by(User.full_name)
        ).all()

        raise HTTPException(
            status_code=409,
            detail=(
                "Scheduling conflict or approved leave for: "
                + ", ".join(names)
                + ". Select another time or participants."
            ),
        )


# EXISTING TASKORA NOTIFICATIONS

def add_notification(
    db,
    meeting,
    sender_id,
    recipient_ids,
    title,
    message_prefix,
):
    meeting_time = meeting.starts_at.astimezone(
        IST
    ).strftime("%d %b %Y, %I:%M %p IST")

    for recipient_id in recipient_ids:
        if recipient_id == sender_id:
            continue

        db.add(
            Notification(
                recipient_id=recipient_id,
                sender_id=sender_id,
                project_id=meeting.project_id,
                notification_type="announcement",
                title=title,
                message=(
                    f"{message_prefix}: {meeting.title}. "
                    f"Scheduled time: {meeting_time}. "
                    "Open Meeting Scheduler for details."
                ),
            )
        )


# MEETING RESPONSE

def serialize_meeting(db, meeting, user):
    organizer = db.get(User, meeting.organizer_id)

    client = (
        db.get(Client, meeting.client_id)
        if meeting.client_id is not None
        else None
    )

    project = (
        db.get(Project, meeting.project_id)
        if meeting.project_id is not None
        else None
    )

    rows = db.execute(
        select(MeetingParticipant, User)
        .join(
            User,
            User.id == MeetingParticipant.user_id,
        )
        .where(
            MeetingParticipant.meeting_id == meeting.id
        )
        .order_by(User.full_name, User.id)
    ).all()

    participants = []
    my_rsvp_status = None

    for participant, person in rows:
        if participant.user_id == user.id:
            my_rsvp_status = participant.rsvp_status

        view_note = (
            can_manage(meeting, user)
            or participant.user_id == user.id
        )

        participants.append({
            "user_id": person.id,
            "full_name": person.full_name,
            "role": person.role,
            "rsvp_status": participant.rsvp_status,
            "response_note": (
                participant.response_note
                if view_note
                else None
            ),
            "responded_at": participant.responded_at,
        })

    return {
        "id": meeting.id,
        "title": meeting.title,
        "meeting_type": meeting.meeting_type,
        "organizer_id": meeting.organizer_id,
        "organizer_name": organizer.full_name,
        "client_id": meeting.client_id,
        "client_name": (
            client.company or client.name
            if client is not None
            else None
        ),
        "project_id": meeting.project_id,
        "project_name": (
            project.name if project is not None else None
        ),
        "starts_at": meeting.starts_at,
        "ends_at": meeting.ends_at,
        "agenda": meeting.agenda,
        "location": meeting.location,
        "meeting_url": meeting.meeting_url,
        "status": meeting.status,
        "version": meeting.version,
        "can_manage": can_manage(meeting, user),
        "can_respond": (
            my_rsvp_status is not None
            and user.id != meeting.organizer_id
            and meeting.status == "scheduled"
            and meeting.ends_at > utc_now()
        ),
        "my_rsvp_status": my_rsvp_status,
        "participants": participants,
        "created_at": meeting.created_at,
        "updated_at": meeting.updated_at,
    }


def meeting_values(data):
    values = data.model_dump(
        exclude={"participant_ids", "version"},
    )

    values["project_id"] = (
        str(data.project_id)
        if data.project_id is not None
        else None
    )

    values["starts_at"] = data.starts_at.astimezone(
        timezone.utc
    )

    values["ends_at"] = data.ends_at.astimezone(
        timezone.utc
    )

    return values


# GET CLIENTS, PROJECTS AND AVAILABLE INVITEES

@router.get("/options")
def get_meeting_options(
    response: Response,
    client_id: int | None = None,
    project_id: UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_organizer),
):
    if user.role == "hr":
        if client_id is not None or project_id is not None:
            raise HTTPException(status_code=403, detail="HR meeting scope is internal only.")
        no_store(response)
        return {
            "clients": [], "projects": [],
            "participants": [
                {"id": person.id, "full_name": person.full_name, "role": person.role}
                for person in eligible_users(db, user)
            ],
            "required_participant_ids": [],
        }

    client, project = resolve_scope(
        db, user, client_id, project_id
    )

    clients_query = select(Client).where(
        Client.status != "inactive"
    )

    projects_query = select(Project)

    if user.role == "project_manager":
        clients_query = clients_query.where(
            Client.assigned_manager_id == user.id
        )

        projects_query = projects_query.where(
            Project.manager_id == user.id
        )

    if client is not None:
        projects_query = projects_query.where(
            Project.id.in_(
                select(ClientProjectLink.project_id)
                .where(
                    ClientProjectLink.client_id == client.id
                )
            )
        )

    clients = db.scalars(
        clients_query.order_by(Client.company, Client.name)
    ).all()

    projects = db.scalars(
        projects_query.order_by(Project.name)
    ).all()

    users = eligible_users(db, user, project)

    manager_id = assigned_client_manager(db, client)

    no_store(response)

    return {
        "clients": [
            {
                "id": item.id,
                "name": item.company or item.name,
                "assigned_manager_id": item.assigned_manager_id,
            }
            for item in clients
        ],
        "projects": [
            {
                "id": item.id,
                "name": item.name,
            }
            for item in projects
        ],
        "participants": [
            {
                "id": person.id,
                "full_name": person.full_name,
                "role": person.role,
            }
            for person in users
        ],
        "required_participant_ids": (
            [manager_id] if manager_id else []
        ),
    }


# CREATE MEETING

@router.post(
    "/",
    response_model=MeetingResponse,
    status_code=201,
)
def create_meeting(
    data: MeetingCreate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_organizer),
):
    lock_scheduler(db)

    if data.starts_at <= utc_now():
        raise HTTPException(
            status_code=422,
            detail="Select a future meeting start time.",
        )

    participant_ids = resolve_participants(
        db, user, user.id, data
    )

    check_availability(
        db,
        participant_ids,
        data.starts_at,
        data.ends_at,
    )

    meeting = BusinessMeeting(
        organizer_id=user.id,
        **meeting_values(data),
    )

    db.add(meeting)
    db.flush()

    for participant_id in participant_ids:
        organizer = participant_id == user.id

        db.add(
            MeetingParticipant(
                meeting_id=meeting.id,
                user_id=participant_id,
                rsvp_status=(
                    "accepted" if organizer else "pending"
                ),
                responded_at=(
                    utc_now() if organizer else None
                ),
            )
        )

    add_notification(
        db,
        meeting,
        user.id,
        participant_ids,
        "New meeting invitation",
        "You have been invited to a meeting",
    )

    save_changes(db)
    db.refresh(meeting)

    no_store(response)

    return serialize_meeting(db, meeting, user)


# ROLE-BASED MEETING CALENDAR

@router.get(
    "/",
    response_model=MeetingListResponse,
)
def list_meetings(
    response: Response,
    start_date: date | None = None,
    end_date: date | None = None,
    status: MeetingStatus | None = None,
    mine: bool = False,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_user),
):
    first_day = start_date or datetime.now(IST).date()

    try:
        last_day = end_date or (
            first_day + timedelta(days=30)
        )

        if (
            last_day < first_day
            or (last_day - first_day).days > 92
        ):
            raise ValueError

        window_start = datetime.combine(
            first_day, time.min, tzinfo=IST
        )

        window_end = datetime.combine(
            last_day + timedelta(days=1),
            time.min,
            tzinfo=IST,
        )

    except (ValueError, OverflowError):
        raise HTTPException(
            status_code=422,
            detail="Select a valid date range of up to 93 days.",
        )

    conditions = [
        BusinessMeeting.starts_at < window_end,
        BusinessMeeting.ends_at > window_start,
    ]

    if user.role != "admin" or mine:
        conditions.append(
            BusinessMeeting.id.in_(
                select(MeetingParticipant.meeting_id)
                .where(
                    MeetingParticipant.user_id == user.id
                )
            )
        )

    if status is not None:
        conditions.append(
            BusinessMeeting.status == status
        )

    total = db.scalar(
        select(func.count(BusinessMeeting.id))
        .where(*conditions)
    ) or 0

    meetings = db.scalars(
        select(BusinessMeeting)
        .where(*conditions)
        .order_by(
            BusinessMeeting.starts_at,
            BusinessMeeting.id,
        )
        .offset(skip)
        .limit(limit)
    ).all()

    no_store(response)

    return {
        "items": [
            serialize_meeting(db, meeting, user)
            for meeting in meetings
        ],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


# INDIVIDUAL MEETING DETAILS

@router.get(
    "/{meeting_id}",
    response_model=MeetingResponse,
)
def meeting_details(
    meeting_id: UUID,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_user),
):
    meeting = get_meeting(db, meeting_id, user)

    no_store(response)

    return serialize_meeting(db, meeting, user)


# EDIT OR RESCHEDULE MEETING

@router.patch(
    "/{meeting_id}",
    response_model=MeetingResponse,
)
def update_meeting(
    meeting_id: UUID,
    data: MeetingUpdate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_organizer),
):
    lock_scheduler(db)

    meeting = get_meeting(
        db, meeting_id, user, for_update=True
    )

    ensure_editable(
        meeting, user, data.version
    )

    if (
        data.starts_at != meeting.starts_at
        and data.starts_at <= utc_now()
    ):
        raise HTTPException(
            status_code=422,
            detail="Reschedule to a future start time.",
        )

    if data.ends_at <= utc_now():
        raise HTTPException(
            status_code=409,
            detail="Completed or past meetings cannot be rescheduled with an elapsed end time.",
        )

    participant_ids = resolve_participants(
        db, user, meeting.organizer_id, data
    )

    check_availability(
        db,
        participant_ids,
        data.starts_at,
        data.ends_at,
        exclude_meeting_id=meeting.id,
    )

    existing = {
        item.user_id: item
        for item in db.scalars(
            select(MeetingParticipant)
            .where(
                MeetingParticipant.meeting_id == meeting.id
            )
        ).all()
    }

    removed_ids = set(existing) - participant_ids

    for participant_id in removed_ids:
        db.delete(existing[participant_id])

    for key, value in meeting_values(data).items():
        setattr(meeting, key, value)

    for participant_id in participant_ids:
        organizer = participant_id == meeting.organizer_id

        participant = existing.get(participant_id)

        if participant is None:
            participant = MeetingParticipant(
                meeting_id=meeting.id,
                user_id=participant_id,
            )

            db.add(participant)

        participant.rsvp_status = (
            "accepted" if organizer else "pending"
        )

        participant.response_note = None

        participant.responded_at = (
            utc_now() if organizer else None
        )

    meeting.version += 1
    meeting.updated_at = utc_now()

    add_notification(
        db,
        meeting,
        user.id,
        participant_ids,
        "Meeting updated",
        "Meeting details have changed. Please confirm again",
    )

    add_notification(
        db,
        meeting,
        user.id,
        removed_ids,
        "Meeting invitation withdrawn",
        "You are no longer invited to this meeting",
    )

    save_changes(db)
    db.refresh(meeting)

    no_store(response)

    return serialize_meeting(db, meeting, user)


# CANCEL OR COMPLETE MEETING

@router.patch(
    "/{meeting_id}/status",
    response_model=MeetingResponse,
)
def change_meeting_status(
    meeting_id: UUID,
    data: MeetingStatusUpdate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_organizer),
):
    lock_scheduler(db)

    meeting = get_meeting(
        db, meeting_id, user, for_update=True
    )

    ensure_editable(
        meeting, user, data.version
    )

    if (
        data.status == "completed"
        and utc_now() < meeting.starts_at
    ):
        raise HTTPException(
            status_code=409,
            detail="The meeting has not started yet.",
        )

    meeting.status = data.status
    meeting.version += 1
    meeting.updated_at = utc_now()

    participants = db.scalars(
        select(MeetingParticipant.user_id)
        .where(
            MeetingParticipant.meeting_id == meeting.id
        )
    ).all()

    add_notification(
        db,
        meeting,
        user.id,
        participants,
        f"Meeting {data.status}",
        f"The meeting has been {data.status}",
    )

    save_changes(db)
    db.refresh(meeting)

    no_store(response)

    return serialize_meeting(db, meeting, user)


# ACCEPT OR DECLINE MEETING INVITATION

@router.patch(
    "/{meeting_id}/rsvp",
    response_model=MeetingResponse,
)
def respond_to_meeting(
    meeting_id: UUID,
    data: MeetingRSVPUpdate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_meeting_user),
):
    lock_scheduler(db)

    meeting = get_meeting(
        db, meeting_id, user, for_update=True
    )

    participant = db.get(
        MeetingParticipant,
        (meeting.id, user.id),
    )

    if (
        participant is None
        or user.id == meeting.organizer_id
    ):
        raise HTTPException(
            status_code=403,
            detail="Meeting organizer or non-participant cannot submit an RSVP.",
        )

    if meeting.version != data.version:
        raise HTTPException(
            status_code=409,
            detail="Meeting details changed. Refresh before responding.",
        )

    if (
        meeting.status != "scheduled"
        or meeting.ends_at <= utc_now()
    ):
        raise HTTPException(
            status_code=409,
            detail="This meeting is no longer accepting responses.",
        )

    if data.rsvp_status == "accepted":
        check_availability(
            db,
            {user.id},
            meeting.starts_at,
            meeting.ends_at,
            exclude_meeting_id=meeting.id,
        )

    note = (
        data.response_note.strip()
        if data.response_note
        else None
    )

    if (
        participant.rsvp_status != data.rsvp_status
        or participant.response_note != note
    ):
        participant.rsvp_status = data.rsvp_status
        participant.response_note = note
        participant.responded_at = utc_now()

        add_notification(
            db,
            meeting,
            user.id,
            [meeting.organizer_id],
            "Meeting invitation response",
            f"{user.full_name} {data.rsvp_status} the invitation",
        )

        save_changes(db)

    no_store(response)

    return serialize_meeting(db, meeting, user)

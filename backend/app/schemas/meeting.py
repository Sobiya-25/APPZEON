from datetime import datetime, timedelta
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


MeetingType = Literal[
    "client_meeting",
    "project_meeting",
    "internal",
    "company_wide",
]

MeetingStatus = Literal[
    "scheduled",
    "completed",
    "cancelled",
]

RSVPStatus = Literal[
    "pending",
    "accepted",
    "declined",
]


class MeetingFields(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(
        min_length=2,
        max_length=150,
    )

    meeting_type: MeetingType

    client_id: int | None = Field(
        default=None,
        ge=1,
    )

    project_id: UUID | None = None

    starts_at: AwareDatetime
    ends_at: AwareDatetime

    agenda: str | None = Field(
        default=None,
        max_length=5000,
    )

    location: str | None = Field(
        default=None,
        max_length=250,
    )

    meeting_url: str | None = Field(
        default=None,
        max_length=2048,
    )

    participant_ids: list[UUID] = Field(
        default_factory=list,
        max_length=300,
    )

    @field_validator(
        "agenda", "location", "meeting_url",
        mode="before",
    )
    @classmethod
    def clean_optional(cls, value):
        if isinstance(value, str):
            return value.strip() or None

        return value

    @field_validator("meeting_url")
    @classmethod
    def validate_meeting_url(cls, value):
        if value is None:
            return value

        try:
            parsed = urlsplit(value)

            if (
                parsed.scheme.lower() != "https"
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
            ):
                raise ValueError(
                    "Provide a valid HTTPS meeting link."
                )

        except ValueError:
            raise ValueError(
                "Provide a valid HTTPS meeting link."
            )

        return value

    @model_validator(mode="after")
    def validate_meeting(self):
        if self.ends_at <= self.starts_at:
            raise ValueError(
                "Meeting end time must be after start time."
            )

        if self.ends_at - self.starts_at > timedelta(hours=24):
            raise ValueError(
                "A meeting cannot exceed 24 hours."
            )

        if (
            self.meeting_type == "client_meeting"
            and self.client_id is None
        ):
            raise ValueError(
                "Select a client for the client meeting."
            )

        if (
            self.meeting_type != "client_meeting"
            and self.client_id is not None
        ):
            raise ValueError(
                "Only client meetings can include a client."
            )

        if (
            self.meeting_type == "project_meeting"
            and self.project_id is None
        ):
            raise ValueError(
                "Select a project."
            )

        if (
            self.meeting_type == "company_wide"
            and self.project_id is not None
        ):
            raise ValueError(
                "Company meetings do not require a project."
            )

        if len(set(self.participant_ids)) != len(
            self.participant_ids
        ):
            raise ValueError(
                "Duplicate participants are not allowed."
            )

        return self


class MeetingCreate(MeetingFields):
    pass


class MeetingUpdate(MeetingFields):
    version: int = Field(ge=1)


class MeetingStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["completed", "cancelled"]
    version: int = Field(ge=1)


class MeetingRSVPUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    rsvp_status: Literal["accepted", "declined"]

    response_note: str | None = Field(
        default=None,
        max_length=1000,
    )

    version: int = Field(ge=1)


class MeetingParticipantResponse(BaseModel):
    user_id: str
    full_name: str
    role: str
    rsvp_status: RSVPStatus
    response_note: str | None = None
    responded_at: datetime | None = None


class MeetingResponse(BaseModel):
    id: str
    title: str
    meeting_type: MeetingType
    organizer_id: str
    organizer_name: str
    client_id: int | None
    client_name: str | None
    project_id: str | None
    project_name: str | None
    starts_at: datetime
    ends_at: datetime
    agenda: str | None
    location: str | None
    meeting_url: str | None
    status: MeetingStatus
    version: int
    can_manage: bool
    can_respond: bool
    my_rsvp_status: RSVPStatus | None = None
    participants: list[MeetingParticipantResponse]
    created_at: datetime
    updated_at: datetime


    @model_validator(mode="after")
    def protect_participant_privacy(self):
        if not self.can_manage:
            self.participants = []

        return self


class MeetingListResponse(BaseModel):
    items: list[MeetingResponse]
    total: int
    skip: int
    limit: int

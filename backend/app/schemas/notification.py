from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class NotificationCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    recipient_ids: list[UUID] = Field(
        default_factory=list,
        max_length=100,
    )

    send_to_all: bool = False

    project_id: UUID | None = None

    title: str = Field(
        min_length=1,
        max_length=150,
    )

    message: str = Field(
        min_length=1,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_recipients(self):
        if self.send_to_all and self.recipient_ids:
            raise ValueError(
                "Select specific recipients or send to all."
            )

        if not self.send_to_all and not self.recipient_ids:
            raise ValueError(
                "Select at least one recipient."
            )

        return self


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    recipient_id: str
    sender_id: str | None
    sender_name: str | None = None
    project_id: str | None
    task_id: str | None
    notification_type: str
    title: str
    message: str
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    unread_count: int


class NotificationSendResponse(BaseModel):
    message: str
    sent_count: int


class NotificationReadResponse(BaseModel):
    message: str
    updated_count: int


class NotificationRecipientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    role: str
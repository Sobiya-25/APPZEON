from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


TaskPriority = Literal["low", "medium", "high", "critical"]
TaskStatus = Literal["pending", "in_progress", "in_review", "completed"]


class TaskCreateRequest(BaseModel):
    project_id: str = Field(min_length=1)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=10000)
    assigned_to: str = Field(min_length=1)
    priority: TaskPriority = "medium"
    start_date: date | None = None
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Task title must contain at least two characters.")
        return value

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValueError("Due date cannot be earlier than start date.")
        return self


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    assigned_to: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    start_date: date | None = None
    due_date: date | None = None
    progress: int | None = Field(default=None, ge=0, le=100)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Task title must contain at least two characters.")
        return value

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValueError("Due date cannot be earlier than start date.")
        return self


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    title: str
    description: str
    assigned_to: str
    assigned_to_name: str
    assigned_to_email: str
    created_by: str
    priority: str
    status: str
    start_date: date | None
    due_date: date | None
    submitted_for_review: bool
    progress: int
    created_at: datetime
    updated_at: datetime
    is_overdue: bool

class TaskDescriptionDraftRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(min_length=2, max_length=200)


class TaskDescriptionDraftResponse(BaseModel):
    title: str
    draft: str = Field(min_length=1, max_length=3000)

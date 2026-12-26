from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


TodoPriority = Literal["low", "medium", "high"]
TodoStatus = Literal["pending", "completed"]


class PersonalTodoCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(min_length=1, max_length=200)
    notes: str = Field(default="", max_length=2000)
    priority: TodoPriority = "medium"
    due_date: date | None = None


class PersonalTodoUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    version: int = Field(
        ge=1,
        le=2147483647,
        strict=True,
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    notes: str | None = Field(default=None, max_length=2000)
    priority: TodoPriority | None = None
    status: TodoStatus | None = None
    due_date: date | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set - {"version"}

        if not fields:
            raise ValueError("Provide at least one field to update.")

        for name in ("title", "priority", "status"):
            if name in fields and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")

        return self


class PersonalTodoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    notes: str
    priority: TodoPriority
    status: TodoStatus
    due_date: date | None

    version: int
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


ProjectStatus = Literal["planned", "active", "on_hold", "completed"]


class ProjectCreateRequest(BaseModel):
    # Reject developer_ids and other unexpected input fields.
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=5000)
    status: ProjectStatus = "planned"
    start_date: date | None = None
    end_date: date | None = None
    manager_id: str = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError(
                "Project name must contain at least two characters."
            )
        return value

    @field_validator("manager_id")
    @classmethod
    def clean_manager_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Please select a Project Manager.")
        return value

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date
            and self.end_date
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "End date cannot be earlier than start date."
            )
        return self


class ProjectUpdateRequest(BaseModel):
    # Reject developer_ids and other unexpected input fields.
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: ProjectStatus | None = None
    start_date: date | None = None
    end_date: date | None = None
    manager_id: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()

        if len(value) < 2:
            raise ValueError(
                "Project name must contain at least two characters."
            )

        return value

    @field_validator("manager_id")
    @classmethod
    def clean_manager_id(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Project Manager cannot be empty.")

        return value

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date
            and self.end_date
            and self.end_date < self.start_date
        ):
            raise ValueError(
                "End date cannot be earlier than start date."
            )

        return self


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    status: str
    start_date: date | None
    end_date: date | None
    manager_id: str

    manager_name: str | None = None

    # Kept in the response for existing project-membership display
    # and frontend compatibility. It is NOT accepted in create/update.
    developer_ids: list[str]

    created_by: str
    created_at: datetime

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
    admin_verification_status: str
    admin_verification_version: int
    admin_reviewed_by: str | None
    admin_reviewed_name: str | None
    admin_reviewed_at: datetime | None
    admin_review_note: str | None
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

class TaskAdminVerificationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    decision: Literal["verified", "changes_requested"]
    version: int = Field(ge=1, le=2147483647, strict=True)
    review_note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_review_note(self):
        if (
            self.decision == "changes_requested"
            and not self.review_note
        ):
            raise ValueError(
                "Remarks are required when requesting changes."
            )

        return self

class TaskAdminVerificationHistoryEntry(BaseModel):
    id: str
    action: str
    reviewer_name: str | None
    details: str
    created_at: datetime



class TaskSubmissionRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    completion_description: str = Field(
        min_length=10,
        max_length=3000,
    )

    github_repo_url: str | None = Field(
        default=None, max_length=500
    )

    branch_name: str | None = Field(
        default=None, max_length=200
    )

    github_pr_url: str | None = Field(
        default=None, max_length=500
    )

    testing_notes: str = Field(
        default="", max_length=3000
    )

    @field_validator(
        "github_repo_url",
        "github_pr_url",
        "branch_name",
        mode="before",
    )
    @classmethod
    def empty_to_none(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("github_repo_url", "github_pr_url")
    @classmethod
    def validate_github_url(cls, value, info):
        import re

        if value is None:
            return None

        value = value.rstrip("/")

        match = re.fullmatch(
            r"https://github\.com/([A-Za-z0-9-]+)/"
            r"([A-Za-z0-9_.-]+)"
            r"(?:/pull/([1-9][0-9]*))?",
            value,
        )

        if not match or match.group(2) in {".", ".."}:
            raise ValueError("Enter a valid HTTPS GitHub URL.")

        if info.field_name == "github_repo_url" and match.group(3):
            raise ValueError("Enter a GitHub repository URL.")

        if info.field_name == "github_pr_url" and not match.group(3):
            raise ValueError("Enter a GitHub pull request URL.")

        return value

    @model_validator(mode="after")
    def validate_repository_match(self):
        if self.github_repo_url and self.github_pr_url:
            pr_repository = self.github_pr_url.rsplit("/pull/", 1)[0]

            if pr_repository.lower() != self.github_repo_url.lower():
                raise ValueError(
                    "The pull request must belong to the specified repository."
                )

        return self


class TaskSubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    submitted_by: str | None
    submitted_by_name: str
    completion_description: str
    github_repo_url: str | None
    branch_name: str | None
    github_pr_url: str | None
    testing_notes: str
    created_at: datetime

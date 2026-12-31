from datetime import date, datetime, time
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


PlanCategory = Literal[
    "business",
    "interview",
    "onboarding",
    "follow_up",
    "review",
    "other",
]

PlanPriority = Literal[
    "low",
    "medium",
    "high",
]

PlanStatus = Literal[
    "pending",
    "completed",
    "cancelled",
]


class AdminPlanFields(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(
        min_length=2,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=3000,
    )

    category: PlanCategory = "business"

    plan_date: date

    scheduled_time: time | None = None

    priority: PlanPriority = "medium"

    @field_validator("plan_date")
    @classmethod
    def validate_plan_date(cls, value):
        if not date(2000, 1, 1) <= value <= date(2100, 12, 31):
            raise ValueError(
                "Select a date between 2000 and 2100."
            )

        return value

    @field_validator("scheduled_time")
    @classmethod
    def validate_scheduled_time(cls, value):
        if value is not None and value.tzinfo is not None:
            raise ValueError(
                "Enter local IST time without an offset."
            )

        return value


class AdminPlanCreate(AdminPlanFields):
    pass


class AdminPlanUpdate(AdminPlanFields):
    version: int = Field(ge=1)


class AdminPlanStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: PlanStatus
    version: int = Field(ge=1)


class AdminPlanResponse(AdminPlanFields):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: PlanStatus

    created_by: str
    updated_by: str | None

    completed_at: datetime | None

    version: int

    created_at: datetime
    updated_at: datetime


class PlannerActivity(BaseModel):
    source: Literal[
        "manual",
        "meeting",
        "client_followup",
        "employee_joining",
        "task_deadline",
        "personal_todo",
        "hr_interview",
        "hr_onboarding",
    ]

    source_id: str

    title: str
    category: str

    activity_date: date
    scheduled_time: time | None = None

    starts_at: datetime | None = None
    ends_at: datetime | None = None

    description: str | None = None

    status: str
    priority: str | None = None
    version: int | None = None


class PlannerCalendarResponse(BaseModel):
    today: date
    start_date: date
    end_date: date

    today_meetings: list[PlannerActivity]
    activities: list[PlannerActivity]

    overdue_manual_count: int

    total: int
    skip: int
    limit: int

from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class LeaveApplyRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    leave_type: Literal[
        "casual",
        "sick",
        "annual",
        "unpaid",
        "other",
    ]

    start_date: date
    end_date: date

    reason: str = Field(
        min_length=1,
        max_length=1000,
    )

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError(
                "End date cannot be before start date."
            )

        return self


class LeaveDecisionRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    status: Literal["approved", "rejected"]

    review_note: str | None = Field(
        default=None,
        max_length=1000,
    )


class LeaveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    employee_name: str | None = None

    leave_type: str
    start_date: date
    end_date: date

    total_days: int

    reason: str
    status: str

    reviewed_by: str | None
    review_note: str | None
    reviewed_at: datetime | None

    created_at: datetime


class LeaveDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]

class LeaveDraftResponse(BaseModel):
    decision: Literal["approved", "rejected"]
    draft: str = Field(min_length=1, max_length=500)


class LeaveApplicationDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leave_type: Literal[
        "casual", "sick", "annual", "unpaid", "other"
    ]


class LeaveApplicationDraftResponse(LeaveApplicationDraftRequest):
    draft: str = Field(min_length=1, max_length=500)

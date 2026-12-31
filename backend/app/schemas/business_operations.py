
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from urllib.parse import urlsplit

from pydantic import (
    BaseModel, ConfigDict, Field, EmailStr,
    AwareDatetime, model_validator,
)

Money = Annotated[
    Decimal,
    Field(gt=0, max_digits=14, decimal_places=2)
]

Currency = Literal["INR", "USD", "EUR", "GBP"]


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class HiringCreate(Input):
    required_rounds: int = Field(2, ge=1, le=8)
    title: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=100)
    positions: int = Field(ge=1, le=100)
    skills: str = Field(min_length=2, max_length=3000)
    experience: str = Field(min_length=1, max_length=150)
    description: str | None = Field(None, max_length=5000)
    priority: Literal["low", "medium", "high"] = "medium"
    project_id: UUID | None = None


class HiringStatus(Input):
    status: Literal["open", "in_progress", "closed", "cancelled"]
    version: int = Field(ge=1)


class CandidateCreate(Input):
    hiring_request_id: int = Field(ge=1)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(None, max_length=30)
    qualification: str | None = Field(None, max_length=200)
    experience_months: int = Field(ge=0, le=720)
    skills: str = Field(min_length=1, max_length=3000)


class CandidateEdit(Input):
    version: int = Field(ge=1)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(None, max_length=30)
    qualification: str | None = Field(None, max_length=200)
    experience_months: int | None = Field(None, ge=0, le=720)
    skills: str | None = Field(None, min_length=1, max_length=3000)


class CandidateStage(Input):
    stage: Literal["shortlisted", "selected", "rejected"]
    version: int = Field(ge=1)


class InterviewCreate(Input):
    round_number: int = Field(ge=1, le=8)
    round_type: Literal["technical", "managerial", "hr", "final", "other"] = "technical"
    candidate_id: int = Field(ge=1)
    interviewer_id: UUID
    title: str = Field(min_length=2, max_length=150)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    location: str | None = Field(None, max_length=250)
    meeting_url: str | None = Field(None, max_length=2048)

    @model_validator(mode="after")
    def validate_schedule(self):
        duration = self.ends_at - self.starts_at

        if duration <= timedelta(0) or duration > timedelta(hours=8):
            raise ValueError("Interview duration must be between 0 and 8 hours.")

        if self.meeting_url:
            url = urlsplit(self.meeting_url)
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                raise ValueError("A valid HTTPS meeting URL is required.")

        return self


class InterviewDecision(Input):
    technical_score: int | None = Field(None, ge=1, le=5)
    communication_score: int | None = Field(None, ge=1, le=5)
    problem_solving_score: int | None = Field(None, ge=1, le=5)
    recommendation: Literal["pass", "hold", "reject"] | None = None
    status: Literal["completed", "cancelled"]
    feedback: str | None = Field(None, max_length=5000)
    version: int = Field(ge=1)


class OnboardingCreate(Input):
    candidate_id: int = Field(ge=1)
    joining_date: date
    notes: str | None = Field(None, max_length=3000)


class OnboardingUpdate(Input):
    version: int = Field(ge=1)
    welcome_done: bool
    access_ready: bool
    orientation_done: bool
    notes: str | None = Field(None, max_length=3000)


class EmployeeLink(Input):
    employee_user_id: UUID
    version: int = Field(ge=1)


class HRReportCreate(Input):
    report_date: date
    summary: str = Field(min_length=2, max_length=5000)
    blockers: str | None = Field(None, max_length=3000)


class InvoiceCreate(Input):
    request_id: UUID
    client_id: int = Field(ge=1)
    project_id: UUID | None = None
    issuer_name: str = Field(min_length=2, max_length=200)
    issuer_address: str | None = Field(None, max_length=1000)
    description: str = Field(min_length=2, max_length=3000)
    invoice_date: date
    due_date: date
    currency: Currency = "INR"
    amount: Money


class PaymentCreate(Input):
    request_id: UUID
    amount: Money
    payment_date: date
    method: Literal["bank_transfer", "upi", "cash", "cheque", "other"]
    reference: str | None = Field(None, max_length=150)
    notes: str | None = Field(None, max_length=1000)


class PaymentReversal(Input):
    reason: str = Field(min_length=3, max_length=1000)


class InterviewRoundReview(Input):
    legacy_round_number: int | None = Field(
        default=None, ge=1, le=8
    )
    legacy_round_type: Literal[
        "technical", "managerial", "hr", "final", "other"
    ] | None = None
    version: int = Field(ge=1)
    review_status: Literal["cleared", "hold", "retry"]
    review_notes: str = Field(min_length=2, max_length=3000)


class HiringApprovalRequest(Input):
    version: int = Field(ge=1)
    hr_recommendation: Literal["hire", "do_not_hire"]
    hr_notes: str = Field(min_length=2, max_length=3000)


class HiringApprovalDecision(Input):
    version: int = Field(ge=1)
    decision: Literal["approved", "rejected", "more_evaluation"]
    admin_notes: str = Field(min_length=2, max_length=3000)


class InterviewerAuthorization(Input):
    enabled: bool


class HiringRoundsUpdate(Input):
    version: int = Field(ge=1)
    required_rounds: int = Field(ge=1, le=8)

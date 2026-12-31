from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ServiceType = Literal[
    "website",
    "application",
    "maintenance",
    "redesign",
    "api_integration",
    "testing",
    "deployment",
    "consulting",
    "other",
]

Platform = Literal[
    "web",
    "android",
    "ios",
    "mobile",
    "web_and_mobile",
    "desktop",
    "api",
    "other",
]

RequirementStatus = Literal[
    "pending",
    "in_discussion",
    "finalized",
    "cancelled",
]

ProposalStatus = Literal[
    "not_sent",
    "sent",
    "negotiating",
    "approved",
    "rejected",
]

Currency = Literal[
    "INR", "USD", "EUR", "GBP", "AED", "SGD"
]

class ClientRequirementFields(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str | None = Field(
        default=None,
        min_length=2,
        max_length=180,
    )

    service_type: ServiceType | None = None
    platform: Platform | None = None

    requirements: str | None = Field(
        default=None, max_length=5000
    )

    proposal_notes: str | None = Field(
        default=None, max_length=5000
    )

    estimated_budget: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=14,
        decimal_places=2,
        allow_inf_nan=False,
    )

    budget_currency: Currency | None = None
    delivery_date: date | None = None
    requirement_status: RequirementStatus | None = None
    proposal_status: ProposalStatus | None = None

    project_id: str | None = Field(
        default=None, min_length=1, max_length=36
    )

class ClientRequirementCreate(ClientRequirementFields):
    title: str = Field(min_length=2, max_length=180)
    service_type: ServiceType
    budget_currency: Currency = "INR"
    requirement_status: RequirementStatus = "pending"
    proposal_status: ProposalStatus = "not_sent"

class ClientRequirementUpdate(ClientRequirementFields):
    version: int = Field(ge=1)

class ClientRequirementResponse(ClientRequirementCreate):
    id: int
    client_id: int
    request_code: str
    project_name: str | None = None
    created_by: str | None = None
    version: int
    created_at: datetime
    updated_at: datetime

class ClientRequirementList(BaseModel):
    items: list[ClientRequirementResponse]
    total: int
    skip: int
    limit: int

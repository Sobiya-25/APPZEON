from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)

ClientStatus = Literal[
    "new",
    "in_discussion",
    "proposal",
    "negotiating",
    "confirmed",
    "inactive",
]

class ClientFields(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str | None = Field(
        default=None, min_length=2, max_length=150
    )

    company: str | None = Field(
        default=None, max_length=200
    )

    email: EmailStr | None = None

    phone: str | None = Field(
        default=None, max_length=30
    )

    industry: str | None = Field(
        default=None, max_length=100
    )

    requirements: str | None = Field(
        default=None, max_length=5000
    )

    notes: str | None = Field(
        default=None, max_length=5000
    )

    status: ClientStatus | None = None

    follow_up_date: date | None = None

    assigned_manager_id: str | None = Field(
        default=None, max_length=36
    )

    @field_validator(
        "company", "email", "phone", "industry",
        "requirements", "notes", "assigned_manager_id",
        mode="before",
    )
    @classmethod
    def clean_optional_fields(cls, value):
        if isinstance(value, str):
            return value.strip() or None

        return value

class ClientCreate(ClientFields):
    name: str = Field(min_length=2, max_length=150)
    status: ClientStatus = "new"

class ClientUpdate(ClientFields):
    version: int = Field(ge=1)

class ClientResponse(ClientFields):
    id: int
    client_code: str
    name: str
    status: ClientStatus
    assigned_manager_name: str | None = None
    project_count: int = 0
    created_by: str | None = None
    version: int
    created_at: datetime
    updated_at: datetime

class ClientListResponse(BaseModel):
    items: list[ClientResponse]
    total: int
    skip: int
    limit: int

class ClientProjectResponse(BaseModel):
    project_id: str
    project_name: str

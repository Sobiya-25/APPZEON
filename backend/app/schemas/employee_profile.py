from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EmployeeFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department: str | None = Field(default=None, max_length=100)
    designation: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    joining_date: date | None = None

    employment_type: Literal[
        "full_time",
        "part_time",
        "contract",
        "internship",
        "temporary",
    ] | None = None

    employment_status: Literal[
        "onboarding",
        "active",
        "notice_period",
        "resigned",
        "terminated",
        "inactive",
    ] | None = None

    work_mode: Literal[
        "remote",
        "hybrid",
        "on_site",
    ] | None = None

    work_location: str | None = Field(default=None, max_length=150)
    qualification: str | None = Field(default=None, max_length=200)

    experience_months: int | None = Field(
        default=None, ge=0, le=1200
    )

    skills: list[str] | None = Field(
        default=None, max_length=30
    )

    reporting_manager_id: str | None = Field(
        default=None, max_length=36
    )

    @field_validator("skills")
    @classmethod
    def validate_skills(cls, value):
        if value is None:
            return None

        result = []
        seen = set()

        for item in value:
            skill = item.strip()

            if len(skill) > 60:
                raise ValueError("Skills must not exceed 60 characters.")

            if skill and skill.casefold() not in seen:
                result.append(skill)
                seen.add(skill.casefold())

        return result


class EmployeeProfileUpdate(EmployeeFields):
    version: int = Field(ge=1)

    emergency_contact_name: str | None = Field(
        default=None, max_length=100
    )
    emergency_contact_relationship: str | None = Field(
        default=None, max_length=50
    )
    emergency_contact_phone: str | None = Field(
        default=None, max_length=30
    )

    @field_validator("emergency_contact_phone")
    @classmethod
    def validate_emergency_phone(cls, value):
        if value is None or not value.strip():
            return None

        value = value.strip()

        allowed = "0123456789+()- "

        if any(character not in allowed for character in value):
            raise ValueError("Enter a valid contact number.")

        digits = sum(character in "0123456789" for character in value)

        if not 7 <= digits <= 15:
            raise ValueError(
                "Contact number must contain 7 to 15 digits."
            )

        return value


class EmployeeDirectoryItem(EmployeeFields):
    user_id: str
    profile_id: int | None = None
    employee_code: str | None = None
    full_name: str
    email: str
    role: str
    is_active: bool
    profile_created: bool
    has_photo: bool = False
    reporting_manager_name: str | None = None
    skills: list[str] = Field(default_factory=list)
    version: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class EmployeeProfileResponse(EmployeeDirectoryItem):
    emergency_contact_name: str | None = None
    emergency_contact_relationship: str | None = None
    emergency_contact_phone: str | None = None


class EmployeeDirectoryResponse(BaseModel):
    items: list[EmployeeDirectoryItem]
    total: int
    skip: int
    limit: int

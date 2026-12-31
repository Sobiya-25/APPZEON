from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel


AvailabilityStatus = Literal[
    "available",
    "meeting_conflict",
    "on_leave",
    "pending_leave",
    "not_joined",
]

AttendanceStatus = Literal[
    "checked_in",
    "checked_out",
    "not_recorded",
    "future_date",
]


class BusyPeriod(BaseModel):
    starts_at: datetime
    ends_at: datetime


class DailyAvailability(BaseModel):
    date: date
    availability_status: AvailabilityStatus
    attendance_status: AttendanceStatus

    approved_leave: bool
    pending_leave: bool

    meeting_count: int
    slot_conflict_count: int

    busy_periods: list[BusyPeriod]


class EmployeeAvailabilityResponse(BaseModel):
    user_id: str
    full_name: str
    role: str

    department: str | None
    designation: str | None

    days: list[DailyAvailability]


class AvailabilityCalendarResponse(BaseModel):
    as_of: datetime
    timezone: str
    scope: str

    start_date: date
    end_date: date

    slot_start: time | None
    slot_end: time | None

    total: int
    skip: int
    limit: int

    employees: list[EmployeeAvailabilityResponse]
    notes: list[str]

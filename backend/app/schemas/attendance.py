from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    employee_name: str | None = None

    work_date: date
    check_in_at: datetime
    check_out_at: datetime | None

    worked_minutes: int | None = None

    status: Literal["checked_in", "checked_out"]

    created_at: datetime

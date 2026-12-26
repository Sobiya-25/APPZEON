from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DailyReportKey(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    project_id: str = Field(min_length=1, max_length=36)
    report_date: date


class DailyReportFacts(BaseModel):
    activity_events: int = Field(ge=0)
    tasks_with_activity: int = Field(ge=0)
    submissions: int = Field(ge=0)

    activities: list[str] = Field(default_factory=list)
    submitted_work: list[str] = Field(default_factory=list)


class DailyReportDraftRequest(DailyReportKey):
    use_ai: bool = False


class DailyReportDraftResponse(BaseModel):
    project_id: str
    report_date: date
    facts: DailyReportFacts
    draft: str
    ai_used: bool
    ai_message: str | None = None


class DailyReportSaveRequest(DailyReportKey):
    report_text: str = Field(
        min_length=10,
        max_length=12000,
    )

    version: int = Field(
        default=0,
        ge=0,
        strict=True,
    )


class DailyReportSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(
        ge=1,
        strict=True,
    )


class DailyReportResponse(BaseModel):
    id: str
    project_id: str
    project_name: str
    developer_id: str
    developer_name: str
    report_date: date
    report_text: str
    activity_snapshot: DailyReportFacts
    status: Literal["draft", "submitted"]
    version: int
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime

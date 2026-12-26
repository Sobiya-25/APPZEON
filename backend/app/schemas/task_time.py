from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TaskEstimateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estimated_minutes: int | None = Field(
        ...,
        ge=1,
        le=60000,
        strict=True,
    )


class TimerTransitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(
        ge=1,
        le=2147483647,
        strict=True,
    )


class TaskTimeSessionResponse(BaseModel):
    id: str
    task_id: str
    task_title: str
    developer_id: str
    developer_name: str

    status: Literal["running", "paused", "stopped"]

    accumulated_ms: int
    elapsed_ms: int
    version: int

    started_at: datetime
    running_since: datetime | None
    stopped_at: datetime | None
    updated_at: datetime
    as_of: datetime


class TaskTimeSummary(BaseModel):
    task_id: str
    estimated_minutes: int | None

    tracked_ms: int
    stopped_ms: int
    session_count: int

    open_session: TaskTimeSessionResponse | None
    as_of: datetime


class ProjectTimeSummary(BaseModel):
    project_id: str
    project_name: str

    task_count: int
    estimated_task_count: int
    total_estimated_minutes: int

    tracked_ms: int
    stopped_ms: int

    as_of: datetime

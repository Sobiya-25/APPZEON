from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TaskAttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    uploaded_by: str | None
    original_name: str
    content_type: str
    size_bytes: int
    sha256: str
    created_at: datetime

import hashlib
import logging
import re

from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import quote
from zipfile import ZipFile, BadZipFile

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    Task,
    TaskAttachment,
    User,
)
from app.routes.auth import get_current_user
from app.routes.tasks import (
    get_task_for_user,
    log_task_activity,
    notify_project_manager,
)
from app.schemas.attachment import TaskAttachmentResponse


router = APIRouter(
    prefix="/api/tasks",
    tags=["Task Attachments"],
)

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_ATTACHMENTS = 10

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".zip": "application/zip",
    ".docx": (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    ),
    ".xlsx": (
        "application/vnd.openxmlformats-officedocument"
        ".spreadsheetml.sheet"
    ),
}


def validate_filename(filename: str) -> str:
    if (
        not filename
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._ -]{0,254}",
            filename,
        )
        or ".." in filename
        or filename.endswith((" ", "."))
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename. Use letters, numbers, spaces, hyphens or underscores.",
        )

    extension = PurePosixPath(filename).suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type.",
        )

    return filename


def validate_archive(content: bytes, extension: str):
    try:
        with ZipFile(BytesIO(content)) as archive:

            entries = archive.infolist()

            if len(entries) > 2000:
                raise ValueError("Too many archive entries.")

            if sum(item.file_size for item in entries) > 100 * 1024 * 1024:
                raise ValueError("Archive expanded size is too large.")

            for item in entries:
                name = item.filename.replace("\\", "/")
                path = PurePosixPath(name)

                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or ":" in name
                    or item.flag_bits & 1
                ):
                    raise ValueError("Unsupported archive contents.")

            names = set(archive.namelist())

            if extension == ".docx":
                if not {
                    "[Content_Types].xml",
                    "word/document.xml",
                }.issubset(names):
                    raise ValueError("Invalid DOCX structure.")

            if extension == ".xlsx":
                if not {
                    "[Content_Types].xml",
                    "xl/workbook.xml",
                }.issubset(names):
                    raise ValueError("Invalid XLSX structure.")

            if extension in {".docx", ".xlsx"}:
                if any(
                    name.lower().endswith("vbaproject.bin")
                    for name in names
                ):
                    raise ValueError("Macro-enabled files are not supported.")

    except (BadZipFile, ValueError) as exc:
        raise HTTPException(
            status_code=415,
            detail="Invalid or unsupported archive/document.",
        ) from exc


def validate_file_content(
    filename: str,
    content: bytes,
) -> str:

    extension = PurePosixPath(filename).suffix.lower()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Empty files cannot be uploaded.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 10 MiB.",
        )

    valid = True

    if extension == ".pdf":
        valid = content.startswith(b"%PDF-")

    elif extension == ".png":
        valid = content.startswith(b"\x89PNG\r\n\x1a\n")

    elif extension in {".jpg", ".jpeg"}:
        valid = content.startswith(b"\xff\xd8\xff")

    elif extension == ".txt":
        try:
            text = content.decode("utf-8-sig")

            valid = not any(
                ord(char) < 32
                and char not in "\r\n\t"
                for char in text
            )
        except UnicodeDecodeError:
            valid = False

    elif extension in {".zip", ".docx", ".xlsx"}:
        validate_archive(content, extension)

    if not valid:
        raise HTTPException(
            status_code=415,
            detail="File content does not match its supported file type.",
        )

    return ALLOWED_TYPES[extension]


def require_attachment_write_access(
    task: Task,
    current_user: User,
):
    if (
        current_user.role != "developer"
        or task.assigned_to != current_user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="Only the assigned developer can modify attachments.",
        )

    if task.status not in {"pending", "in_progress"}:
        raise HTTPException(
            status_code=409,
            detail="Attachments cannot be modified during review or after completion.",
        )


def get_attachment(
    db: Session,
    task_id: str,
    attachment_id: str,
) -> TaskAttachment:

    attachment = db.scalar(
        select(TaskAttachment).where(
            TaskAttachment.id == attachment_id,
            TaskAttachment.task_id == task_id,
        )
    )

    if attachment is None:
        raise HTTPException(
            status_code=404,
            detail="Attachment not found.",
        )

    return attachment


def commit_changes(db: Session):
    try:
        db.commit()

    except SQLAlchemyError as exc:
        db.rollback()

        logger.exception("Task attachment database operation failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to save attachment changes.",
        ) from exc


@router.post(
    "/{task_id}/attachments",
    response_model=TaskAttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_attachment(
    task_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "developer":
        raise HTTPException(
            status_code=403,
            detail="Only developers can upload completed work.",
        )

    task = get_task_for_user(
        db,
        task_id,
        current_user,
        for_update=True,
    )

    require_attachment_write_access(
        task,
        current_user,
    )

    attachment_count = db.scalar(
        select(func.count(TaskAttachment.id)).where(
            TaskAttachment.task_id == task.id
        )
    )

    if attachment_count >= MAX_ATTACHMENTS:
        raise HTTPException(
            status_code=409,
            detail="Maximum limit of 10 attachments reached.",
        )

    filename = validate_filename(file.filename or "")

    try:
        content = file.file.read(MAX_FILE_SIZE + 1)
    finally:
        file.file.close()

    content_type = validate_file_content(
        filename,
        content,
    )

    checksum = hashlib.sha256(content).hexdigest()

    attachment = TaskAttachment(
        task_id=task.id,
        uploaded_by=current_user.id,
        original_name=filename,
        content_type=content_type,
        size_bytes=len(content),
        sha256=checksum,
        content=content,
    )

    db.add(attachment)

    log_task_activity(
        db,
        current_user.id,
        "task_attachment_uploaded",
        task,
        f"Uploaded attachment '{filename}'.",
    )

    notify_project_manager(
        db,
        task,
        current_user,
        "announcement",
        "Task attachment uploaded",
        (
            f"{current_user.full_name} uploaded "
            f"'{filename}' to task '{task.title}'."
        ),
    )

    commit_changes(db)
    db.refresh(attachment)

    return TaskAttachmentResponse.model_validate(attachment)


@router.get(
    "/{task_id}/attachments",
    response_model=list[TaskAttachmentResponse],
)
def list_attachments(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = get_task_for_user(
        db,
        task_id,
        current_user,
    )

    attachments = db.scalars(
        select(TaskAttachment)
        .where(TaskAttachment.task_id == task.id)
        .order_by(TaskAttachment.created_at.desc())
    ).all()

    return [
        TaskAttachmentResponse.model_validate(attachment)
        for attachment in attachments
    ]


@router.get(
    "/{task_id}/attachments/{attachment_id}/download",
)
def download_attachment(
    task_id: str,
    attachment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = get_task_for_user(
        db,
        task_id,
        current_user,
    )

    attachment = get_attachment(
        db,
        task.id,
        attachment_id,
    )

    content = attachment.content

    if (
        len(content) != attachment.size_bytes
        or hashlib.sha256(content).hexdigest() != attachment.sha256
    ):
        raise HTTPException(
            status_code=500,
            detail="Attachment integrity verification failed.",
        )

    filename = quote(
        attachment.original_name,
        safe="",
    )

    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{filename}"
            ),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete(
    "/{task_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_attachment(
    task_id: str,
    attachment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "developer":
        raise HTTPException(
            status_code=403,
            detail="Only developers can remove their attachments.",
        )

    task = get_task_for_user(
        db,
        task_id,
        current_user,
        for_update=True,
    )

    require_attachment_write_access(
        task,
        current_user,
    )

    attachment = get_attachment(
        db,
        task.id,
        attachment_id,
    )

    if attachment.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only remove your own attachments.",
        )

    filename = attachment.original_name

    db.delete(attachment)

    log_task_activity(
        db,
        current_user.id,
        "task_attachment_deleted",
        task,
        f"Removed attachment '{filename}'.",
    )

    commit_changes(db)

    return Response(status_code=204)

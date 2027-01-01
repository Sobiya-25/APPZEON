
import uuid
from datetime import datetime, timezone, date

from sqlalchemy import BigInteger, Index, text as sql_text
from sqlalchemy import (
    String,
    Text,
    DateTime,
    Date,
    ForeignKey,
    Boolean,
    Integer,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy import JSON
from sqlalchemy import LargeBinary
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.tenancy import COMPANY_DEFAULT_SQL


def new_id():
    return str(uuid.uuid4())


def utc_now():
    return datetime.now(timezone.utc)


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(63), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, server_default=sql_text("now()"))


class CompanyOwned:
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id"),
        nullable=False, index=True, server_default=sql_text(COMPANY_DEFAULT_SQL),
    )


class User(CompanyOwned, Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    __table_args__ = (UniqueConstraint("company_id", "email", name="uq_users_company_email"),)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    can_conduct_interviews: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sql_text("false"), nullable=False)
    token_version: Mapped[int] = mapped_column(
    Integer,
    default=0,
    server_default="0",
    nullable=False,
)


class Project(CompanyOwned, Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="planned", index=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    manager_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ProjectMember(CompanyOwned, Base):
    __tablename__ = "project_members"

    __table_args__ = (
        UniqueConstraint("project_id", "developer_id", name="uq_project_developer"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    developer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class Task(CompanyOwned, Base):
    __tablename__ = "tasks"

    __table_args__ = (
        CheckConstraint(
            "estimated_minutes IS NULL OR "
            "(estimated_minutes >= 1 AND estimated_minutes <= 60000)",
            name="ck_task_estimated_minutes",
        ),

        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')",
            name="ck_task_priority",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'in_review', 'completed')",
            name="ck_task_status",
        ),
        CheckConstraint(
            "progress >= 0 AND progress <= 100",
            name="ck_task_progress",
        ),
        CheckConstraint(
            "admin_verification_status IN "
            "('not_requested', 'awaiting_verification', "
            "'verified', 'changes_requested')",
            name="ck_task_admin_verification_status",
        ),
        CheckConstraint(
            "admin_verification_version >= 0",
            name="ck_task_admin_verification_version",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)

    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")

    assigned_to: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="pending", index=True, nullable=False
    )

    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    submitted_for_review: Mapped[bool] = mapped_column(Boolean, default=False)
    progress: Mapped[int] = mapped_column(Integer, default=0)

    estimated_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )


    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    admin_verification_status: Mapped[str] = mapped_column(
        String(30),
        default="not_requested",
        server_default="not_requested",
        index=True,
        nullable=False,
    )

    admin_verification_version: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )

    admin_reviewed_by: Mapped[str | None] = mapped_column(
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
            name="fk_tasks_admin_reviewed_by_users",
        ),
        nullable=True,
    )

    admin_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    admin_review_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )


class TaskComment(CompanyOwned, Base):
    __tablename__ = "task_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ActivityLog(CompanyOwned, Base):
    __tablename__ = "activity_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
class PasswordReset(CompanyOwned, Base):
    __tablename__ = "password_resets"

    __table_args__ = (
        CheckConstraint(
            "failed_attempts >= 0",
            name="ck_reset_failed_attempts",
        ),
        CheckConstraint(
            "request_count >= 0",
            name="ck_reset_request_count",
        ),
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    otp_digest: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    otp_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failed_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    reset_token_digest: Mapped[str | None] = mapped_column(
        String(64),
        unique=True,
        nullable=True,
    )

    reset_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    request_window_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    request_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
class Notification(CompanyOwned, Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    recipient_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    sender_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )

    task_id: Mapped[str | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    )

    notification_type: Mapped[str] = mapped_column(
        String(30),
        default="announcement",
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

class AttendanceRecord(CompanyOwned, Base):
    __tablename__ = "attendance_records"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "work_date",
            name="uq_attendance_user_date",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="ck_attendance_time",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    work_date: Mapped[date] = mapped_column(
        Date,
        index=True,
        nullable=False,
    )

    check_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    check_out_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class LeaveRequest(CompanyOwned, Base):
    __tablename__ = "leave_requests"

    __table_args__ = (
        CheckConstraint(
            "end_date >= start_date",
            name="ck_leave_date_range",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')",
            name="ck_leave_status",
        ),
        CheckConstraint(
            "leave_type IN ('casual', 'sick', 'annual', 'unpaid', 'other')",
            name="ck_leave_type",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )

    leave_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        index=True,
        nullable=False,
    )

    reviewed_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    review_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

class TaskAttachment(CompanyOwned, Base):
    __tablename__ = "task_attachments"

    __table_args__ = (
        CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 10485760",
            name="ck_task_attachment_size",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    task_id: Mapped[str] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    uploaded_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    original_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    content_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    content: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False,
        deferred=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )



class TaskSubmission(CompanyOwned, Base):
    __tablename__ = "task_submissions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    task_id: Mapped[str] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    submitted_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    submitted_by_name: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    completion_description: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    github_repo_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    branch_name: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    github_pr_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    testing_notes: Mapped[str] = mapped_column(
        Text, default="", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )



class DailyWorkReport(CompanyOwned, Base):
    __tablename__ = "daily_work_reports"

    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "developer_id",
            "report_date",
            name="uq_daily_work_report_project_developer_date",
        ),
        CheckConstraint(
            "status IN ('draft', 'submitted')",
            name="ck_daily_work_report_status",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_daily_work_report_version",
        ),
        CheckConstraint(
            "(status = 'draft' AND submitted_at IS NULL) OR "
            "(status = 'submitted' AND submitted_at IS NOT NULL)",
            name="ck_daily_work_report_submitted_at",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )

    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    developer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        index=True,
        nullable=False,
    )

    report_date: Mapped[date] = mapped_column(
        Date, index=True, nullable=False
    )

    report_text: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    activity_snapshot: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), default="draft", nullable=False
    )

    version: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )



class TaskTimeSession(CompanyOwned, Base):
    __tablename__ = "task_time_sessions"

    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'paused', 'stopped')",
            name="ck_task_time_session_status",
        ),
        CheckConstraint(
            "accumulated_ms >= 0",
            name="ck_task_time_session_duration",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_task_time_session_version",
        ),
        CheckConstraint(
            "(status = 'running' AND running_since IS NOT NULL "
            "AND stopped_at IS NULL) OR "
            "(status = 'paused' AND running_since IS NULL "
            "AND stopped_at IS NULL) OR "
            "(status = 'stopped' AND running_since IS NULL "
            "AND stopped_at IS NOT NULL)",
            name="ck_task_time_session_state",
        ),
        CheckConstraint(
            "(running_since IS NULL OR running_since >= started_at) "
            "AND (stopped_at IS NULL OR stopped_at >= started_at)",
            name="ck_task_time_session_timestamps",
        ),
        Index(
            "uq_task_time_sessions_open_developer",
            "developer_id",
            unique=True,
            postgresql_where=sql_text("stopped_at IS NULL"),
            sqlite_where=sql_text("stopped_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    task_id: Mapped[str] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    developer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        index=True,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="running",
        server_default="running",
        nullable=False,
    )

    accumulated_ms: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
        server_default=sql_text("0"),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default=sql_text("1"),
        nullable=False,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    running_since: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    stopped_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )



class PersonalTodo(CompanyOwned, Base):
    __tablename__ = "personal_todos"

    __table_args__ = (
        CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_personal_todo_priority",
        ),
        CheckConstraint(
            "status IN ('pending', 'completed')",
            name="ck_personal_todo_status",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_personal_todo_version",
        ),
        CheckConstraint(
            "(status = 'pending' AND completed_at IS NULL) OR "
            "(status = 'completed' AND completed_at IS NOT NULL)",
            name="ck_personal_todo_completion",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    notes: Mapped[str] = mapped_column(
        Text,
        default="",
        nullable=False,
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        default="medium",
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
    )

    due_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )



class EmployeeProfile(CompanyOwned, Base):
    __tablename__ = "employee_profiles"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            name="uq_employee_profiles_user_id",
        ),
        CheckConstraint(
            "experience_months IS NULL OR experience_months >= 0",
            name="ck_employee_experience",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    department: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    designation: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    emergency_contact_name: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    emergency_contact_relationship: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )

    emergency_contact_phone: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    joining_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    employment_type: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    employment_status: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    work_mode: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    work_location: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )

    qualification: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    experience_months: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    skills: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=sql_text("'[]'"),
        nullable=False,
    )

    reporting_manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )



class EmployeeProfilePhoto(CompanyOwned, Base):
    __tablename__ = "employee_profile_photos"

    __table_args__ = (
        CheckConstraint(
            "octet_length(content) BETWEEN 1 AND 2097152",
            name="ck_employee_photo_size",
        ),
    )

    profile_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("employee_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )

    content: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )


class Client(CompanyOwned, Base):
    __tablename__ = "clients"

    __table_args__ = (
        CheckConstraint(
            "status IN ('new', 'in_discussion', 'proposal', "
            "'negotiating', 'confirmed', 'inactive')",
            name="ck_client_status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    company: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    email: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    industry: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    requirements: Mapped[str | None] = mapped_column(
        String(5000), nullable=True
    )

    notes: Mapped[str | None] = mapped_column(
        String(5000), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="new",
        server_default="new",
        index=True,
        nullable=False,
    )

    follow_up_date: Mapped[date | None] = mapped_column(
        Date,
        index=True,
        nullable=True,
    )

    assigned_manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

class ClientProjectLink(CompanyOwned, Base):
    __tablename__ = "client_project_links"

    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True,
    )

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )



from decimal import Decimal
from sqlalchemy import Numeric

class ClientRequirement(CompanyOwned, Base):
    __tablename__ = "client_requirements"

    __table_args__ = (
        CheckConstraint(
            "estimated_budget IS NULL OR estimated_budget >= 0",
            name="ck_client_requirement_budget",
        ),
        CheckConstraint(
            "requirement_status IN "
            "('pending','in_discussion','finalized','cancelled')",
            name="ck_client_requirement_status",
        ),
        CheckConstraint(
            "proposal_status IN "
            "('not_sent','sent','negotiating','approved','rejected')",
            name="ck_client_requirement_proposal",
        ),
        CheckConstraint(
            "project_id IS NULL OR "
            "(requirement_status = 'finalized' "
            "AND proposal_status = 'approved')",
            name="ck_client_requirement_project",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(180), nullable=False
    )

    service_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    platform: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    requirements: Mapped[str | None] = mapped_column(
        String(5000), nullable=True
    )

    proposal_notes: Mapped[str | None] = mapped_column(
        String(5000), nullable=True
    )

    estimated_budget: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    budget_currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        server_default="INR",
        nullable=False,
    )

    delivery_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    requirement_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        server_default="pending",
        nullable=False,
    )

    proposal_status: Mapped[str] = mapped_column(
        String(30),
        default="not_sent",
        server_default="not_sent",
        nullable=False,
    )

    project_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "client_project_links.project_id",
            ondelete="SET NULL",
        ),
        index=True,
        nullable=True,
    )

    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )



# ROLE-BASED MEETING SCHEDULER

class BusinessMeeting(CompanyOwned, Base):
    __tablename__ = "business_meetings"

    __table_args__ = (
        CheckConstraint(
            "meeting_type IN "
            "('client_meeting','project_meeting',"
            "'internal','company_wide')",
            name="ck_business_meeting_type",
        ),
        CheckConstraint(
            "status IN ('scheduled','completed','cancelled')",
            name="ck_business_meeting_status",
        ),
        CheckConstraint(
            "ends_at > starts_at",
            name="ck_business_meeting_time",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    meeting_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True,
    )

    organizer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    agenda: Mapped[str | None] = mapped_column(
        String(5000),
        nullable=True,
    )

    location: Mapped[str | None] = mapped_column(
        String(250),
        nullable=True,
    )

    meeting_url: Mapped[str | None] = mapped_column(
        String(2048),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="scheduled",
        server_default="scheduled",
        nullable=False,
        index=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )


class MeetingParticipant(CompanyOwned, Base):
    __tablename__ = "meeting_participants"

    __table_args__ = (
        CheckConstraint(
            "rsvp_status IN ('pending','accepted','declined')",
            name="ck_meeting_participant_rsvp",
        ),
    )

    meeting_id: Mapped[str] = mapped_column(
        ForeignKey(
            "business_meetings.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )

    rsvp_status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        nullable=False,
    )

    response_note: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    invited_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )


# Admin Daily Planner

from datetime import time as PlannerTime
from sqlalchemy import Time as PlannerTimeType


class AdminPlanItem(CompanyOwned, Base):
    __tablename__ = "admin_plan_items"

    __table_args__ = (
        CheckConstraint(
            "category IN ('business', 'interview', "
            "'onboarding', 'follow_up', 'review', 'other')",
            name="ck_admin_plan_category",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_admin_plan_priority",
        ),
        CheckConstraint(
            "status IN ('pending', 'completed', 'cancelled')",
            name="ck_admin_plan_status",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    category: Mapped[str] = mapped_column(
        String(30),
        default="business",
        server_default="business",
        nullable=False,
        index=True,
    )

    plan_date: Mapped[date] = mapped_column(
        Date,
        index=True,
        nullable=False,
    )

    scheduled_time: Mapped[PlannerTime | None] = mapped_column(
        PlannerTimeType(timezone=False),
        nullable=True,
    )

    priority: Mapped[str] = mapped_column(
        String(10),
        default="medium",
        server_default="medium",
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        nullable=False,
        index=True,
    )

    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    updated_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=sql_text("now()"),
        nullable=False,
    )

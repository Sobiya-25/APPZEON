"""Add task time tracking.

Revision ID: d83f1b2c649e
Revises: c6a8e1d294b7
"""

from alembic import op
import sqlalchemy as sa


revision = "d83f1b2c649e"
down_revision = "c6a8e1d294b7"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "tasks",
        sa.Column(
            "estimated_minutes",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "ck_task_estimated_minutes",
        "tasks",
        "estimated_minutes IS NULL OR "
        "(estimated_minutes >= 1 AND estimated_minutes <= 60000)",
    )

    op.create_table(
        "task_time_sessions",

        sa.Column(
            "id",
            sa.String(36),
            primary_key=True,
        ),

        sa.Column(
            "task_id",
            sa.String(36),
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),

        sa.Column(
            "developer_id",
            sa.String(36),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(20),
            server_default="running",
            nullable=False,
        ),

        sa.Column(
            "accumulated_ms",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),

        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),

        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "running_since",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "stopped_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.CheckConstraint(
            "status IN ('running', 'paused', 'stopped')",
            name="ck_task_time_session_status",
        ),

        sa.CheckConstraint(
            "accumulated_ms >= 0",
            name="ck_task_time_session_duration",
        ),

        sa.CheckConstraint(
            "version >= 1",
            name="ck_task_time_session_version",
        ),

        sa.CheckConstraint(
            "(status = 'running' AND running_since IS NOT NULL "
            "AND stopped_at IS NULL) OR "
            "(status = 'paused' AND running_since IS NULL "
            "AND stopped_at IS NULL) OR "
            "(status = 'stopped' AND running_since IS NULL "
            "AND stopped_at IS NOT NULL)",
            name="ck_task_time_session_state",
        ),

        sa.CheckConstraint(
            "(running_since IS NULL OR running_since >= started_at) "
            "AND (stopped_at IS NULL OR stopped_at >= started_at)",
            name="ck_task_time_session_timestamps",
        ),
    )

    op.create_index(
        "ix_task_time_sessions_task_id",
        "task_time_sessions",
        ["task_id"],
    )

    op.create_index(
        "ix_task_time_sessions_developer_id",
        "task_time_sessions",
        ["developer_id"],
    )

    op.create_index(
        "uq_task_time_sessions_open_developer",
        "task_time_sessions",
        ["developer_id"],
        unique=True,
        postgresql_where=sa.text("stopped_at IS NULL"),
        sqlite_where=sa.text("stopped_at IS NULL"),
    )


def downgrade():
    op.drop_index(
        "uq_task_time_sessions_open_developer",
        table_name="task_time_sessions",
    )

    op.drop_index(
        "ix_task_time_sessions_developer_id",
        table_name="task_time_sessions",
    )

    op.drop_index(
        "ix_task_time_sessions_task_id",
        table_name="task_time_sessions",
    )

    op.drop_table("task_time_sessions")

    op.drop_constraint(
        "ck_task_estimated_minutes",
        "tasks",
        type_="check",
    )

    op.drop_column("tasks", "estimated_minutes")

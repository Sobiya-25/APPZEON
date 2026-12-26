"""Add daily work reports.

Revision ID: c6a8e1d294b7
Revises: 9c4e2a7b103d
"""

from alembic import op
import sqlalchemy as sa


revision = "c6a8e1d294b7"
down_revision = "9c4e2a7b103d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "daily_work_reports",

        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("developer_id", sa.String(36), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("report_text", sa.Text(), nullable=False),
        sa.Column("activity_snapshot", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),

        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            ondelete="CASCADE",
        ),

        sa.ForeignKeyConstraint(
            ["developer_id"],
            ["users.id"],
        ),

        sa.UniqueConstraint(
            "project_id",
            "developer_id",
            "report_date",
            name="uq_daily_work_report_project_developer_date",
        ),

        sa.CheckConstraint(
            "status IN ('draft', 'submitted')",
            name="ck_daily_work_report_status",
        ),

        sa.CheckConstraint(
            "version >= 1",
            name="ck_daily_work_report_version",
        ),

        sa.CheckConstraint(
            "(status = 'draft' AND submitted_at IS NULL) OR "
            "(status = 'submitted' AND submitted_at IS NOT NULL)",
            name="ck_daily_work_report_submitted_at",
        ),
    )

    for column in ("project_id", "developer_id", "report_date"):
        op.create_index(
            f"ix_daily_work_reports_{column}",
            "daily_work_reports",
            [column],
        )


def downgrade():
    for column in ("report_date", "developer_id", "project_id"):
        op.drop_index(
            f"ix_daily_work_reports_{column}",
            table_name="daily_work_reports",
        )

    op.drop_table("daily_work_reports")
